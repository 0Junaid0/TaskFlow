from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission

from apps.workspaces.models import WorkspaceMember
from apps.workspaces.permissions import CONTRIBUTOR_ROLES, MANAGER_ROLES
from apps.workspaces.selectors import get_workspace_membership

from .models import Task
from .selectors import get_task_by_id


def resolve_task_and_membership(request, view) -> tuple[Task, WorkspaceMember]:
    """Resolve task and verify user belongs to the task's workspace (404 on cross-tenant)."""
    task_id = view.kwargs.get("task_id")
    cached = getattr(request, "_task_cache", None)
    if cached is not None and str(cached[0].id) == str(task_id):
        return cached

    if not task_id or not request.user or not request.user.is_authenticated:
        raise NotFound("Task not found.")

    task = get_task_by_id(task_id=task_id)
    if task is None:
        raise NotFound("Task not found.")

    membership = get_workspace_membership(
        workspace_id=task.project.workspace_id,
        user=request.user,
    )
    if membership is None:
        raise NotFound("Task not found.")

    request._task_cache = (task, membership)
    request.task = task
    request.project = task.project
    request.workspace = task.project.workspace
    request.workspace_membership = membership
    return task, membership


def user_can_delete_task(task: Task, membership: WorkspaceMember) -> bool:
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
    """Enforces task RBAC:
    - GET: any workspace member (including Guest)
    - POST / PATCH: Owner, Admin, Project Manager, Member (Guests are read-only)
    - DELETE (when view.is_task_delete=True): Manager roles or task reporter
    """

    message = "You do not have permission to perform this action on this task."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        task, membership = resolve_task_and_membership(request, view)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        if request.method == "DELETE" and getattr(view, "is_task_delete", False):
            return user_can_delete_task(task, membership)
        return membership.role in CONTRIBUTOR_ROLES
