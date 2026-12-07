from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.services import log_audit_event

from .models import AccountActionToken, User, UserProfile
from .selectors import get_or_create_profile, get_user_by_email, get_valid_action_token
from .tasks import send_password_reset_email_task, send_verification_email_task

EMAIL_VERIFICATION_TTL_HOURS = 24
PASSWORD_RESET_TTL_HOURS = 1


def _issue_jwt_pair(user: User) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }


def _create_action_token(*, user: User, purpose: str, ttl_hours: int) -> str:
    now = timezone.now()
    AccountActionToken.objects.filter(
        user=user,
        purpose=purpose,
        used_at__isnull=True,
    ).update(used_at=now)

    raw_token = AccountActionToken.generate_raw_token()
    AccountActionToken.objects.create(
        user=user,
        purpose=purpose,
        token_hash=AccountActionToken.hash_raw_token(raw_token),
        expires_at=now + timedelta(hours=ttl_hours),
    )
    return raw_token


def _revoke_all_user_tokens(user: User) -> None:
    tokens = OutstandingToken.objects.filter(user=user)
    for token in tokens:
        BlacklistedToken.objects.get_or_create(token=token)


@transaction.atomic
def register_user(
    *,
    email: str,
    password: str,
    first_name: str = "",
    last_name: str = "",
    request=None,
) -> tuple[User, dict[str, str]]:
    normalized_email = email.strip().lower()
    if User.objects.filter(email=normalized_email).exists():
        raise ValidationError({"email": ["An account with this email already exists."]})

    user = User(
        email=normalized_email,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
    )
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise ValidationError({"password": list(exc.messages)}) from exc

    user.set_password(password)
    user.save()
    UserProfile.objects.create(user=user)

    raw_token = _create_action_token(
        user=user,
        purpose=AccountActionToken.Purpose.EMAIL_VERIFICATION,
        ttl_hours=EMAIL_VERIFICATION_TTL_HOURS,
    )
    verification_url = f"{settings.FRONTEND_URL}/verify-email?{urlencode({'token': raw_token})}"
    transaction.on_commit(
        lambda: send_verification_email_task.delay(
            email=user.email,
            first_name=user.first_name,
            verification_url=verification_url,
        )
    )

    log_audit_event(
        action="auth.register",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )
    tokens = _issue_jwt_pair(user)
    return user, tokens


def authenticate_user(*, email: str, password: str, request=None) -> tuple[User, dict[str, str]]:
    normalized_email = email.strip().lower()
    user = authenticate(request=request, username=normalized_email, password=password)
    if user is None:
        log_audit_event(
            action="auth.login_failed",
            metadata={"email": normalized_email},
            request=request,
        )
        raise AuthenticationFailed("Invalid email or password.")

    if not user.is_active:
        raise AuthenticationFailed("This account is inactive.")

    if user.is_suspended:
        log_audit_event(
            action="auth.login_blocked_suspended",
            actor=user,
            target_type="User",
            target_id=str(user.id),
            request=request,
        )
        raise AuthenticationFailed("This account has been suspended.")

    get_or_create_profile(user)
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])

    log_audit_event(
        action="auth.login",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )
    return user, _issue_jwt_pair(user)


def logout_user(*, user: User, refresh_token: str, request=None) -> None:
    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
    except TokenError as exc:
        raise ValidationError({"refresh": ["Invalid or expired refresh token."]}) from exc

    log_audit_event(
        action="auth.logout",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )


@transaction.atomic
def verify_email(*, raw_token: str, request=None) -> User:
    token_obj = get_valid_action_token(
        raw_token=raw_token,
        purpose=AccountActionToken.Purpose.EMAIL_VERIFICATION,
    )
    if token_obj is None:
        raise ValidationError({"token": ["Verification link is invalid or has expired."]})

    user = token_obj.user
    user.is_email_verified = True
    user.save(update_fields=["is_email_verified", "updated_at"])

    token_obj.used_at = timezone.now()
    token_obj.save(update_fields=["used_at", "updated_at"])

    log_audit_event(
        action="auth.email_verified",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )
    return user


@transaction.atomic
def resend_verification_email(*, user: User, request=None) -> None:
    if user.is_email_verified:
        raise ValidationError({"detail": "Email is already verified."})

    raw_token = _create_action_token(
        user=user,
        purpose=AccountActionToken.Purpose.EMAIL_VERIFICATION,
        ttl_hours=EMAIL_VERIFICATION_TTL_HOURS,
    )
    verification_url = f"{settings.FRONTEND_URL}/verify-email?{urlencode({'token': raw_token})}"
    transaction.on_commit(
        lambda: send_verification_email_task.delay(
            email=user.email,
            first_name=user.first_name,
            verification_url=verification_url,
        )
    )
    log_audit_event(
        action="auth.verification_resent",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )


@transaction.atomic
def request_password_reset(*, email: str, request=None) -> None:
    user = get_user_by_email(email)
    if user is None or not user.is_active:
        return

    raw_token = _create_action_token(
        user=user,
        purpose=AccountActionToken.Purpose.PASSWORD_RESET,
        ttl_hours=PASSWORD_RESET_TTL_HOURS,
    )
    reset_url = f"{settings.FRONTEND_URL}/reset-password?{urlencode({'token': raw_token})}"
    transaction.on_commit(
        lambda: send_password_reset_email_task.delay(
            email=user.email,
            first_name=user.first_name,
            reset_url=reset_url,
        )
    )
    log_audit_event(
        action="auth.password_reset_requested",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )


@transaction.atomic
def confirm_password_reset(*, raw_token: str, new_password: str, request=None) -> User:
    token_obj = get_valid_action_token(
        raw_token=raw_token,
        purpose=AccountActionToken.Purpose.PASSWORD_RESET,
    )
    if token_obj is None:
        raise ValidationError({"token": ["Password reset link is invalid or has expired."]})

    user = token_obj.user
    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        raise ValidationError({"new_password": list(exc.messages)}) from exc

    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])

    token_obj.used_at = timezone.now()
    token_obj.save(update_fields=["used_at", "updated_at"])

    _revoke_all_user_tokens(user)

    log_audit_event(
        action="auth.password_reset_confirmed",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )
    return user


@transaction.atomic
def change_password(
    *,
    user: User,
    current_password: str,
    new_password: str,
    request=None,
) -> None:
    if not user.check_password(current_password):
        raise ValidationError({"current_password": ["Current password is incorrect."]})

    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        raise ValidationError({"new_password": list(exc.messages)}) from exc

    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])

    log_audit_event(
        action="auth.password_changed",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )


@transaction.atomic
def update_profile(*, user: User, data: dict, request=None) -> User:
    user_fields = []
    for field in ("first_name", "last_name"):
        if field in data:
            setattr(user, field, data[field].strip())
            user_fields.append(field)
    if user_fields:
        user.save(update_fields=[*user_fields, "updated_at"])

    profile = get_or_create_profile(user)
    profile_fields = []
    for field in ("bio", "job_title", "timezone"):
        if field in data:
            setattr(profile, field, data[field].strip())
            profile_fields.append(field)
    if profile_fields:
        profile.save(update_fields=[*profile_fields, "updated_at"])
    user.profile = profile

    log_audit_event(
        action="auth.profile_updated",
        actor=user,
        target_type="User",
        target_id=str(user.id),
        request=request,
    )
    return user


@transaction.atomic
def update_avatar(*, user: User, image_file, request=None) -> UserProfile:
    if image_file.size > settings.MAX_AVATAR_UPLOAD_SIZE_BYTES:
        raise ValidationError({"avatar": ["Avatar image must be 2 MB or smaller."]})

    content_type = getattr(image_file, "content_type", "")
    if content_type and content_type not in settings.ALLOWED_AVATAR_CONTENT_TYPES:
        raise ValidationError({"avatar": ["Only JPEG, PNG, and WebP images are allowed."]})

    try:
        image_file.seek(0)
        with Image.open(image_file) as img:
            img.verify()
            if img.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValidationError({"avatar": ["Only JPEG, PNG, and WebP images are allowed."]})
        image_file.seek(0)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError({"avatar": ["Uploaded file is not a valid image."]}) from exc

    profile = get_or_create_profile(user)
    if profile.avatar:
        profile.avatar.delete(save=False)

    profile.avatar = image_file
    profile.save(update_fields=["avatar", "updated_at"])

    log_audit_event(
        action="auth.avatar_updated",
        actor=user,
        target_type="UserProfile",
        target_id=str(profile.id),
        request=request,
    )
    return profile
