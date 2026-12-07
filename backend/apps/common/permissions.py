from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class IsPlatformAdmin(BasePermission):
    """Grants access strictly to active, unsuspended Platform Administrators."""

    message = "Platform administrator privileges are required."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        if getattr(user, "is_suspended", False):
            return False
        return getattr(user, "platform_role", None) == User.PlatformRole.PLATFORM_ADMIN
