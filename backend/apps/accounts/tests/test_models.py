import pytest

from apps.accounts.models import User


@pytest.mark.django_db
class TestUserManager:
    def test_create_user_normalizes_email_and_hashes_password(self):
        user = User.objects.create_user(email="Alice@EXAMPLE.com", password="S3cure-pass!")
        assert user.email == "Alice@example.com"
        assert user.check_password("S3cure-pass!")
        assert user.password != "S3cure-pass!"
        assert user.is_active is True
        assert user.is_staff is False
        assert user.is_email_verified is False

    def test_create_user_requires_email(self):
        with pytest.raises(ValueError):
            User.objects.create_user(email="", password="S3cure-pass!")

    def test_create_superuser_sets_flags(self):
        admin = User.objects.create_superuser(email="admin@example.com", password="S3cure-pass!")
        assert admin.is_staff is True
        assert admin.is_superuser is True
        assert admin.is_email_verified is True

    def test_create_superuser_rejects_non_staff(self):
        with pytest.raises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com", password="S3cure-pass!", is_staff=False
            )

    def test_create_superuser_rejects_non_superuser(self):
        with pytest.raises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com", password="S3cure-pass!", is_superuser=False
            )

    def test_user_has_uuid_primary_key_and_str(self):
        user = User.objects.create_user(email="bob@example.com", password="S3cure-pass!")
        assert len(str(user.pk)) == 36
        assert str(user) == "bob@example.com"
