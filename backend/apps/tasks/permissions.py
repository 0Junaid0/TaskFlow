from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission

from apps.projects.models import ProjectMember
from apps.projects.permissions import user_has_project_access
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.permissions import CONTRIBUTOR_ROLES, MANAGER_ROLES
from apps.workspaces.selectors import get_workspace_membership

from .models import Task
from .selectors import get_task_by_id


def resolve_task_and_membership(request, view) -> tuple[Task, WorkspaceMember | None]:
    """Resolve task and verify personal/workspace/guest/private project authorization."""
    task_id = view.kwargs.get("task_id")
    cached = getattr(request, "_task_cache", None)
    if cached is not None and str(cached[0].id) == str(task_id):
        return cached

    if not task_id or not request.user or not request.user.is_authenticated:
        raise NotFound("Task not found.")

    task = get_task_by_id(task_id=task_id)
    if task is None:
        raise NotFound("Task not found.")

    project = task.project
    if project.is_personal:
        if project.personal_owner_id != request.user.id:
            raise NotFound("Task not found.")
        request._task_cache = (task, None)
        request.task = task
        request.project = project
        request.workspace = None
        request.workspace_membership = None
        request.project_membership = None
        return task, None

    membership = get_workspace_membership(
        workspace_id=project.workspace_id,
        user=request.user,
    )
    if membership is None:
        raise NotFound("Task not found.")

    if project.workspace.is_suspended and request.method not in ("GET", "HEAD", "OPTIONS"):
        raise PermissionDenied("This workspace has been suspended by a platform administrator.")

    project_member = ProjectMember.objects.filter(project=project, user=request.user).first()
    if not user_has_project_access(project, membership, project_member, request.user):
        raise NotFound("Task not found.")

    request._task_cache = (task, membership)
    request.task = task
    request.project = project
    request.workspace = project.workspace
    request.workspace_membership = membership
    request.project_membership = project_member
    return task, membership


def user_can_edit_task_details(
    task: Task,
    membership: WorkspaceMember | None,
    user=None,
) -> bool:
    """Only the task creator (reporter), workspace owner, or project manager can edit details."""
    actor = user or (membership.user if membership else None)
    if actor is None or not actor.is_authenticated:
        return False
    if task.project.is_personal:
        return task.project.personal_owner_id == actor.id
    if task.reporter_id == actor.id:
        return True
    if membership is not None and membership.role == WorkspaceMember.Role.OWNER:
        return True
    if task.project.manager_id == actor.id:
        return True
    return ProjectMember.objects.filter(
        project=task.project,
        user_id=actor.id,
        role=ProjectMember.Role.MANAGER,
    ).exists()


def user_can_delete_task(task: Task, membership: WorkspaceMember | None, user=None) -> bool:
    if task.project.is_personal:
        return user is not None and task.project.personal_owner_id == user.id
    if membership is None:
        return False
    if membership.role in MANAGER_ROLES:
        return True
    return task.reporter_id == membership.user_id and membership.role in CONTRIBUTOR_ROLES


class IsTaskWorkspaceMember(BasePermission):
    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        resolve_task_and_membership(request, view)
        return True


class HasTaskAccess(BasePermission):
    """Enforces task RBAC across personal & workspace projects."""

    message = "You do not have permission to perform this action on this task."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        task, membership = resolve_task_and_membership(request, view)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        if task.project.is_personal:
            return task.project.personal_owner_id == request.user.id
        if request.method == "DELETE" and getattr(view, "is_task_delete", False):
            return user_can_delete_task(task, membership, user=request.user)
        return membership is not None and membership.role in CONTRIBUTOR_ROLES
