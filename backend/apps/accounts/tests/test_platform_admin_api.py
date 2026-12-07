import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.audit.models import AuditLog
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestPlatformAdminAndSuspension:
    def test_standard_user_blocked_from_platform_endpoints(self, api_client):
        user = UserFactory(email="std@example.com")
        api_client.force_authenticate(user=user)
        for name in (
            "platform-analytics",
            "platform-users",
            "platform-workspaces",
            "platform-audit-logs",
        ):
            assert api_client.get(reverse(name)).status_code == 403

    def test_platform_admin_not_implicitly_workspace_owner(self, api_client):
        padmin = UserFactory(
            email="sysadmin@example.com",
            platform_role=User.PlatformRole.PLATFORM_ADMIN,
        )
        owner = UserFactory(email="ws_owner@example.com")
        ws = WorkspaceFactory(name="Private Tenant", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)

        api_client.force_authenticate(user=padmin)
        # Platform admin sees metadata in /platform/workspaces/
        assert api_client.get(reverse("platform-workspaces")).json()["count"] == 1
        # But does NOT automatically have access to the private tenant API
        assert (
            api_client.get(
                reverse("workspace-detail", kwargs={"workspace_id": ws.id})
            ).status_code
            == 404
        )

    def test_suspend_and_reactivate_user_invalidates_jwt_and_audits(self, api_client):
        padmin = UserFactory(
            email="padmin@example.com",
            platform_role=User.PlatformRole.PLATFORM_ADMIN,
        )
        target = UserFactory(email="target@example.com", password="StrongPassword!123")

        # Target logs in and obtains active JWT pair
        login_resp = api_client.post(
            reverse("auth-login"),
            {"email": "target@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        assert login_resp.status_code == 200
        tokens = login_resp.json()["tokens"]

        # Platform admin cannot suspend themselves
        api_client.force_authenticate(user=padmin)
        assert (
            api_client.post(
                reverse("platform-user-suspend", kwargs={"user_id": padmin.id}),
                {"reason": "self"},
                format="json",
            ).status_code
            == 400
        )

        # Platform admin suspends target user
        susp_resp = api_client.post(
            reverse("platform-user-suspend", kwargs={"user_id": target.id}),
            {"reason": "Terms violation"},
            format="json",
        )
        assert susp_resp.status_code == 200
        assert susp_resp.json()["is_suspended"] is True
        assert AuditLog.objects.filter(action="platform.user_suspended").exists()

        # Target's existing JWT access token is immediately rejected
        api_client.force_authenticate(user=None)
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        assert api_client.get(reverse("auth-me")).status_code == 401

        # Target cannot refresh token or log in again
        api_client.credentials()
        assert (
            api_client.post(
                reverse("auth-token-refresh"),
                {"refresh": tokens["refresh"]},
                format="json",
            ).status_code
            == 401
        )
        assert (
            api_client.post(
                reverse("auth-login"),
                {"email": "target@example.com", "password": "StrongPassword!123"},
                format="json",
            ).status_code
            == 401
        )

        # Reactivate restores login
        api_client.force_authenticate(user=padmin)
        react_resp = api_client.post(
            reverse("platform-user-reactivate", kwargs={"user_id": target.id})
        )
        assert react_resp.status_code == 200
        assert react_resp.json()["is_suspended"] is False
        assert AuditLog.objects.filter(action="platform.user_reactivated").exists()

        api_client.force_authenticate(user=None)
        assert (
            api_client.post(
                reverse("auth-login"),
                {"email": "target@example.com", "password": "StrongPassword!123"},
                format="json",
            ).status_code
            == 200
        )

    def test_suspend_and_reactivate_workspace_blocks_writes(self, api_client):
        padmin = UserFactory(
            email="ws_padmin@example.com",
            platform_role=User.PlatformRole.PLATFORM_ADMIN,
        )
        owner = UserFactory(email="ws_own@example.com")
        ws = WorkspaceFactory(name="Suspendable Co", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)

        api_client.force_authenticate(user=padmin)
        assert (
            api_client.post(
                reverse("platform-workspace-suspend", kwargs={"workspace_id": ws.id}),
                {"reason": "Billing hold"},
                format="json",
            ).status_code
            == 200
        )
        assert AuditLog.objects.filter(action="platform.workspace_suspended").exists()

        # Owner cannot mutate suspended workspace (403)
        api_client.force_authenticate(user=owner)
        assert (
            api_client.patch(
                reverse("workspace-detail", kwargs={"workspace_id": ws.id}),
                {"name": "Renamed"},
                format="json",
            ).status_code
            == 403
        )

        # Platform admin reactivates workspace -> owner can edit again
        api_client.force_authenticate(user=padmin)
        assert (
            api_client.post(
                reverse("platform-workspace-reactivate", kwargs={"workspace_id": ws.id})
            ).status_code
            == 200
        )
        api_client.force_authenticate(user=owner)
        assert (
            api_client.patch(
                reverse("workspace-detail", kwargs={"workspace_id": ws.id}),
                {"name": "Back Online"},
                format="json",
            ).status_code
            == 200
        )
