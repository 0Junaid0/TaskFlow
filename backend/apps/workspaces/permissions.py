from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission

from .models import WorkspaceMember
from .selectors import get_workspace_membership


def resolve_workspace_membership(request, view) -> WorkspaceMember:
    """Resolve and cache workspace membership on the request.

    Returns 404 (not 403) when the workspace does not exist or the user is not a member,
    preventing tenant ID enumeration / IDOR discovery.
    """
    cached = getattr(request, "_workspace_membership_cache", None)
    workspace_id = view.kwargs.get("workspace_id")
    if cached is not None and str(cached.workspace_id) == str(workspace_id):
        return cached

    if not workspace_id or not request.user or not request.user.is_authenticated:
        raise NotFound("Workspace not found.")

    membership = get_workspace_membership(workspace_id=workspace_id, user=request.user)
    if membership is None:
        raise NotFound("Workspace not found.")

    if membership.workspace.is_suspended and request.method not in ("GET", "HEAD", "OPTIONS"):
        raise PermissionDenied("This workspace has been suspended by a platform administrator.")

    request._workspace_membership_cache = membership
    request.workspace = membership.workspace
    request.workspace_membership = membership
    return membership


class IsWorkspaceMember(BasePermission):
    """Allows access only to verified members of the workspace in URL kwargs."""

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        resolve_workspace_membership(request, view)
        return True


class HasWorkspaceRole(BasePermission):
    """Enforces workspace RBAC based on view `allowed_roles` or `allowed_roles_by_method`."""

    message = "You do not have permission to perform this action in this workspace."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False

        membership = resolve_workspace_membership(request, view)

        roles_by_method = getattr(view, "allowed_roles_by_method", None)
        if roles_by_method and request.method in roles_by_method:
            allowed_roles = roles_by_method[request.method]
        else:
            allowed_roles = getattr(view, "allowed_roles", None)

        if allowed_roles is None:
            return True

        return membership.role in allowed_roles


ADMIN_ROLES = {WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN}
MANAGER_ROLES = {
    WorkspaceMember.Role.OWNER,
    WorkspaceMember.Role.ADMIN,
    WorkspaceMember.Role.PROJECT_MANAGER,
}
CONTRIBUTOR_ROLES = {
    WorkspaceMember.Role.OWNER,
    WorkspaceMember.Role.ADMIN,
    WorkspaceMember.Role.PROJECT_MANAGER,
    WorkspaceMember.Role.MEMBER,
}
ALL_ROLES = set(WorkspaceMember.Role.values)
