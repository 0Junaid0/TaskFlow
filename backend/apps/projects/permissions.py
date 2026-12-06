from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission

from apps.workspaces.models import WorkspaceMember
from apps.workspaces.permissions import ADMIN_ROLES, MANAGER_ROLES
from apps.workspaces.selectors import get_workspace_membership

from .models import Project, ProjectMember
from .selectors import get_project_by_id


def resolve_project_and_membership(request, view) -> tuple[Project, WorkspaceMember]:
    """Resolve project and verify the user belongs to its workspace.

    Raises 404 when the project doesn't exist OR belongs to another workspace,
    preventing cross-tenant IDOR enumeration.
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

    membership = get_workspace_membership(workspace_id=project.workspace_id, user=request.user)
    if membership is None:
        raise NotFound("Project not found.")

    request._project_cache = (project, membership)
    request.project = project
    request.workspace = project.workspace
    request.workspace_membership = membership
    return project, membership


def user_can_manage_project(project: Project, membership: WorkspaceMember) -> bool:
    if membership.role in MANAGER_ROLES:
        return True
    if project.manager_id == membership.user_id:
        return True
    return ProjectMember.objects.filter(
        project=project,
        user_id=membership.user_id,
        role=ProjectMember.Role.MANAGER,
    ).exists()


class IsProjectWorkspaceMember(BasePermission):
    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        resolve_project_and_membership(request, view)
        return True


class HasProjectAccess(BasePermission):
    """Enforces project RBAC per HTTP method:
    - GET: any workspace member
    - PATCH/POST: Owner, Admin, Project Manager, or project's assigned manager
    - DELETE: Owner or Admin (configurable via view.delete_roles)
    """

    message = "You do not have permission to perform this action on this project."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        project, membership = resolve_project_and_membership(request, view)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        if request.method == "DELETE" and getattr(view, "is_project_delete", False):
            return membership.role in ADMIN_ROLES
        return user_can_manage_project(project, membership)
