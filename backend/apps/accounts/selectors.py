from django.utils import timezone

from .models import AccountActionToken, User, UserProfile


def get_user_by_email(email: str) -> User | None:
    return User.objects.select_related("profile").filter(email=email.strip().lower()).first()


def get_or_create_profile(user: User) -> UserProfile:
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def get_valid_action_token(*, raw_token: str, purpose: str) -> AccountActionToken | None:
    token_hash = AccountActionToken.hash_raw_token(raw_token)
    return (
        AccountActionToken.objects.select_related("user")
        .filter(
            token_hash=token_hash,
            purpose=purpose,
            used_at__isnull=True,
            expires_at__gt=timezone.now(),
        )
        .first()
    )
