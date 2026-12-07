from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission

from apps.accounts.models import User
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.permissions import ADMIN_ROLES
from apps.workspaces.selectors import get_workspace_membership

from .models import Project, ProjectMember
from .selectors import get_project_by_id


def user_has_project_access(
    project: Project,
    membership: WorkspaceMember | None,
    project_member: ProjectMember | None,
    user,
) -> bool:
    """Only added project members (or workspace Owner/Admin, or creator/manager) can access."""
    if project.is_personal:
        return project.personal_owner_id == user.id
    if membership is None:
        return False
    if membership.role in ADMIN_ROLES:
        return True
    if project_member is not None:
        return True
    return project.created_by_id == user.id or project.manager_id == user.id


def resolve_project_and_membership(request, view) -> tuple[Project, WorkspaceMember | None]:
    """Resolve project and strictly enforce project membership visibility.

    Returns 404 when the project doesn't exist OR the user is not an added member
    (or workspace Owner/Admin).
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
    if not user_has_project_access(project, membership, project_member, request.user):
        raise NotFound("Project not found.")

    request._project_cache = (project, membership)
    request.project = project
    request.workspace = project.workspace
    request.workspace_membership = membership
    request.project_membership = project_member
    return project, membership


def user_can_edit_project_details(project: Project, user) -> bool:
    """Only the creator/owner who created the project can modify its details."""
    if user is None or not user.is_authenticated:
        return False
    if project.is_personal:
        return project.personal_owner_id == user.id
    return project.created_by_id == user.id


def user_can_manage_project(
    project: Project,
    membership: WorkspaceMember | None,
    user=None,
) -> bool:
    """Can manage project team/invitations (Owner, Admin, project creator, or assigned PM)."""
    if project.is_personal:
        return user is not None and project.personal_owner_id == user.id
    if membership is None:
        return False
    if membership.role in ADMIN_ROLES:
        return True
    if project.created_by_id == membership.user_id or project.manager_id == membership.user_id:
        return True
    return ProjectMember.objects.filter(
        project=project,
        user_id=membership.user_id,
        role=ProjectMember.Role.MANAGER,
    ).exists()


def user_can_remove_protected_project_member(
    membership: WorkspaceMember | None,
    user=None,
) -> bool:
    """Only Workspace Owner or Platform Admin can remove Owner, Admin, or project creator."""
    if (
        user is not None
        and getattr(user, "platform_role", None) == User.PlatformRole.PLATFORM_ADMIN
    ):
        return True
    return membership is not None and membership.role == WorkspaceMember.Role.OWNER


class IsProjectWorkspaceMember(BasePermission):
    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        resolve_project_and_membership(request, view)
        return True


class HasProjectAccess(BasePermission):
    """Enforces project RBAC per HTTP method:
    - GET: added project members (or workspace Owner/Admin)
    - PATCH on project detail: ONLY the project creator
    - DELETE on project detail: Workspace Owner/Admin (or personal owner)
    - Other mutations (members/invitations/archive): project managers / Owner / Admin
    """

    message = "You do not have permission to perform this action on this project."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        project, membership = resolve_project_and_membership(request, view)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        if project.is_personal:
            return project.personal_owner_id == request.user.id
        if request.method == "PATCH" and getattr(view, "is_project_detail", False):
            if user_can_edit_project_details(project, request.user):
                return True
            # Project managers may update ONLY the `progress` field on project details
            payload_keys = set(request.data.keys()) if isinstance(request.data, dict) else set()
            if payload_keys == {"progress"} and user_can_manage_project(
                project, membership, user=request.user
            ):
                return True
            return False
        if request.method == "DELETE" and getattr(view, "is_project_delete", False):
            return membership is not None and membership.role in ADMIN_ROLES
        if request.method == "DELETE" and getattr(view, "is_project_member_detail", False):
            member_id = view.kwargs.get("member_id")
            if (
                member_id
                and ProjectMember.objects.filter(
                    id=member_id,
                    project=project,
                    user=request.user,
                ).exists()
            ):
                return True
        return user_can_manage_project(project, membership, user=request.user)
