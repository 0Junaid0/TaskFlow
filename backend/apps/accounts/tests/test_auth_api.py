from io import BytesIO
from urllib.parse import parse_qs, urlparse

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.audit.models import AuditLog


def _extract_token_from_email(body: str) -> str:
    for token_word in body.split():
        if "token=" in token_word:
            parsed = urlparse(token_word)
            return parse_qs(parsed.query)["token"][0]
    raise AssertionError("No token link found in email body.")


def _make_png_bytes(width: int = 32, height: int = 32) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (width, height), color=(37, 99, 235)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db(transaction=True)
class TestRegistrationAndEmailVerification:
    def test_register_creates_user_profile_tokens_and_sends_verification_email(self, api_client):
        resp = api_client.post(
            reverse("auth-register"),
            {
                "email": "NewUser@Example.com",
                "password": "StrongPassword!123",
                "first_name": "Jane",
                "last_name": "Doe",
            },
            format="json",
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["user"]["email"] == "newuser@example.com"
        assert data["user"]["full_name"] == "Jane Doe"
        assert data["user"]["is_email_verified"] is False
        assert "access" in data["tokens"]
        assert "refresh" in data["tokens"]

        assert len(mail.outbox) == 1
        assert "Verify your TaskFlow email" in mail.outbox[0].subject
        assert AuditLog.objects.filter(action="auth.register").exists()

        # Verify email with the emitted token
        token = _extract_token_from_email(mail.outbox[0].body)
        verify_resp = api_client.post(
            reverse("auth-email-verify"),
            {"token": token},
            format="json",
        )
        assert verify_resp.status_code == 200
        user = User.objects.get(email="newuser@example.com")
        assert user.is_email_verified is True

        # Token is single-use
        reuse_resp = api_client.post(
            reverse("auth-email-verify"),
            {"token": token},
            format="json",
        )
        assert reuse_resp.status_code == 400

    def test_register_rejects_duplicate_email(self, api_client):
        UserFactory(email="dup@example.com")
        resp = api_client.post(
            reverse("auth-register"),
            {"email": "DUP@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        assert resp.status_code == 400
        assert "email" in resp.json()["error"]["details"]

    def test_resend_verification_email(self, api_client):
        user = UserFactory(email="unverified@example.com", is_email_verified=False)
        api_client.force_authenticate(user=user)
        resp = api_client.post(reverse("auth-email-resend"))
        assert resp.status_code == 200
        assert len(mail.outbox) == 1

    def test_resend_verification_rejects_already_verified(self, api_client):
        user = UserFactory(email="verified@example.com", is_email_verified=True)
        api_client.force_authenticate(user=user)
        resp = api_client.post(reverse("auth-email-resend"))
        assert resp.status_code == 400


@pytest.mark.django_db
class TestLoginRefreshLogout:
    def test_login_refresh_rotation_and_logout_revocation(self, api_client):
        UserFactory(email="member@example.com", password="StrongPassword!123")

        login_resp = api_client.post(
            reverse("auth-login"),
            {"email": "member@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        assert login_resp.status_code == 200
        tokens = login_resp.json()["tokens"]
        assert AuditLog.objects.filter(action="auth.login").exists()

        # Rotate refresh token
        refresh_resp = api_client.post(
            reverse("auth-token-refresh"),
            {"refresh": tokens["refresh"]},
            format="json",
        )
        assert refresh_resp.status_code == 200
        rotated = refresh_resp.json()
        assert "access" in rotated
        assert "refresh" in rotated
        assert rotated["refresh"] != tokens["refresh"]

        # Old refresh token is now blacklisted
        old_refresh_resp = api_client.post(
            reverse("auth-token-refresh"),
            {"refresh": tokens["refresh"]},
            format="json",
        )
        assert old_refresh_resp.status_code == 401

        # Logout revokes current refresh token
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {rotated['access']}")
        logout_resp = api_client.post(
            reverse("auth-logout"),
            {"refresh": rotated["refresh"]},
            format="json",
        )
        assert logout_resp.status_code == 200
        assert AuditLog.objects.filter(action="auth.logout").exists()

        # Reusing revoked refresh token fails
        after_logout_resp = api_client.post(
            reverse("auth-token-refresh"),
            {"refresh": rotated["refresh"]},
            format="json",
        )
        assert after_logout_resp.status_code == 401

    def test_login_rejects_invalid_credentials_and_audits_failure(self, api_client):
        UserFactory(email="member@example.com", password="StrongPassword!123")
        resp = api_client.post(
            reverse("auth-login"),
            {"email": "member@example.com", "password": "WrongPassword!123"},
            format="json",
        )
        assert resp.status_code == 401
        log = AuditLog.objects.get(action="auth.login_failed")
        assert "password" not in log.metadata


@pytest.mark.django_db(transaction=True)
class TestPasswordFlows:
    def test_password_reset_flow_and_session_revocation(self, api_client):
        user = UserFactory(email="reset@example.com", password="OldPassword!123")

        # Obtain active session refresh token
        login_resp = api_client.post(
            reverse("auth-login"),
            {"email": "reset@example.com", "password": "OldPassword!123"},
            format="json",
        )
        refresh_token = login_resp.json()["tokens"]["refresh"]

        # Request reset
        req_resp = api_client.post(
            reverse("auth-password-reset"),
            {"email": "reset@example.com"},
            format="json",
        )
        assert req_resp.status_code == 200
        assert len(mail.outbox) == 1
        token = _extract_token_from_email(mail.outbox[0].body)

        # Confirm reset
        confirm_resp = api_client.post(
            reverse("auth-password-reset-confirm"),
            {"token": token, "new_password": "BrandNewPassword!456"},
            format="json",
        )
        assert confirm_resp.status_code == 200
        user.refresh_from_db()
        assert user.check_password("BrandNewPassword!456")

        # Previous refresh token is revoked
        refresh_resp = api_client.post(
            reverse("auth-token-refresh"),
            {"refresh": refresh_token},
            format="json",
        )
        assert refresh_resp.status_code == 401

    def test_password_reset_unknown_email_returns_generic_200(self, api_client):
        resp = api_client.post(
            reverse("auth-password-reset"),
            {"email": "nobody@example.com"},
            format="json",
        )
        assert resp.status_code == 200
        assert len(mail.outbox) == 0

    def test_change_password_validates_current_password(self, api_client):
        user = UserFactory(email="changer@example.com", password="CurrentPassword!123")
        api_client.force_authenticate(user=user)

        bad_resp = api_client.post(
            reverse("auth-password-change"),
            {"current_password": "WrongPassword!123", "new_password": "UpdatedPassword!456"},
            format="json",
        )
        assert bad_resp.status_code == 400

        ok_resp = api_client.post(
            reverse("auth-password-change"),
            {"current_password": "CurrentPassword!123", "new_password": "UpdatedPassword!456"},
            format="json",
        )
        assert ok_resp.status_code == 200
        user.refresh_from_db()
        assert user.check_password("UpdatedPassword!456")


@pytest.mark.django_db
class TestProfileAndAvatar:
    def test_me_requires_authentication(self, api_client):
        resp = api_client.get(reverse("auth-me"))
        assert resp.status_code == 401

    def test_get_and_update_profile(self, api_client):
        user = UserFactory(email="prof@example.com")
        api_client.force_authenticate(user=user)

        get_resp = api_client.get(reverse("auth-me"))
        assert get_resp.status_code == 200
        assert get_resp.json()["email"] == "prof@example.com"

        patch_resp = api_client.patch(
            reverse("auth-me"),
            {
                "first_name": "Ada",
                "last_name": "Lovelace",
                "job_title": "Principal Architect",
                "bio": "Building TaskFlow",
                "timezone": "Europe/London",
            },
            format="json",
        )
        assert patch_resp.status_code == 200
        body = patch_resp.json()
        assert body["full_name"] == "Ada Lovelace"
        assert body["profile"]["job_title"] == "Principal Architect"
        assert body["profile"]["timezone"] == "Europe/London"

    def test_avatar_upload_accepts_valid_png_and_rejects_invalid_file(
        self, api_client, settings, tmp_path
    ):
        settings.MEDIA_ROOT = tmp_path
        user = UserFactory(email="avatar@example.com")
        api_client.force_authenticate(user=user)

        valid_file = SimpleUploadedFile("pic.png", _make_png_bytes(), content_type="image/png")
        resp = api_client.post(
            reverse("auth-me-avatar"), {"avatar": valid_file}, format="multipart"
        )
        assert resp.status_code == 200
        assert resp.json()["profile"]["avatar_url"] is not None

        bad_file = SimpleUploadedFile("script.txt", b"not an image", content_type="text/plain")
        bad_resp = api_client.post(
            reverse("auth-me-avatar"), {"avatar": bad_file}, format="multipart"
        )
        assert bad_resp.status_code == 400
