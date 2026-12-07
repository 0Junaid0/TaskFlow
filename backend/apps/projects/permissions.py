from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission

from apps.workspaces.models import WorkspaceMember
from apps.workspaces.permissions import ADMIN_ROLES, MANAGER_ROLES
from apps.workspaces.selectors import get_workspace_membership

from .models import Project, ProjectMember
from .selectors import get_project_by_id


def resolve_project_and_membership(request, view) -> tuple[Project, WorkspaceMember | None]:
    """Resolve project and verify tenant/personal/guest/private visibility.

    Returns 404 on unauthorized or missing projects (IDOR protection).
    """
    project_id = view.kwargs.get("project_id")
    cached = getattr(request, "_project_cache", None)
    if cached is not None and str(cached[0].id) == str(project_id):
        return cached

    if not project_id or not request.user or not request.user.is_authenticated:
        raise NotFound("Project not found.")

    project = get_project_by_id(project_id=project_id)
    if project is None:
        raise NotFound("Project not found.")

    # Personal project: strictly isolated to personal_owner
    if project.is_personal:
        if project.personal_owner_id != request.user.id:
            raise NotFound("Project not found.")
        request._project_cache = (project, None)
        request.project = project
        request.workspace = None
        request.workspace_membership = None
        request.project_membership = None
        return project, None

    membership = get_workspace_membership(workspace_id=project.workspace_id, user=request.user)
    if membership is None:
        raise NotFound("Project not found.")

    if project.workspace.is_suspended and request.method not in ("GET", "HEAD", "OPTIONS"):
        raise PermissionDenied("This workspace has been suspended by a platform administrator.")

    project_member = ProjectMember.objects.filter(project=project, user=request.user).first()

    # Guests can ONLY access projects they are explicitly invited to
    if membership.role == WorkspaceMember.Role.GUEST and project_member is None:
        raise NotFound("Project not found.")

    # Private projects are visible only to Workspace Owner/Admin or explicit ProjectMembers
    if project.is_private and membership.role not in ADMIN_ROLES and project_member is None:
        raise NotFound("Project not found.")

    request._project_cache = (project, membership)
    request.project = project
    request.workspace = project.workspace
    request.workspace_membership = membership
    request.project_membership = project_member
    return project, membership


def user_can_manage_project(
    project: Project,
    membership: WorkspaceMember | None,
    user=None,
) -> bool:
    if project.is_personal:
        return user is not None and project.personal_owner_id == user.id
    if membership is None:
        return False
    if membership.role in ADMIN_ROLES:
        return True
    if project.manager_id == membership.user_id:
        return True
    if ProjectMember.objects.filter(
        project=project,
        user_id=membership.user_id,
        role=ProjectMember.Role.MANAGER,
    ).exists():
        return True
    # Workspace-level Project Manager can manage non-private projects in the workspace
    return membership.role in MANAGER_ROLES and not project.is_private


class IsProjectWorkspaceMember(BasePermission):
    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        resolve_project_and_membership(request, view)
        return True


class HasProjectAccess(BasePermission):
    """Enforces project RBAC per HTTP method and scope (personal vs. workspace)."""

    message = "You do not have permission to perform this action on this project."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        project, membership = resolve_project_and_membership(request, view)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        if project.is_personal:
            return project.personal_owner_id == request.user.id
        if request.method == "DELETE" and getattr(view, "is_project_delete", False):
            return membership is not None and membership.role in ADMIN_ROLES
        return user_can_manage_project(project, membership, user=request.user)
