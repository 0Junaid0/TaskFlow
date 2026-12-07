from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.accounts.services import _revoke_all_user_tokens
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.projects.models import Project
from apps.tasks.models import Task
from apps.workspaces.models import Workspace


def get_platform_analytics() -> dict:
    user_agg = User.objects.aggregate(
        total_users=Count("id"),
        active_users=Count("id", filter=Q(is_active=True, is_suspended=False)),
        suspended_users=Count("id", filter=Q(is_suspended=True)),
        platform_admins=Count("id", filter=Q(platform_role=User.PlatformRole.PLATFORM_ADMIN)),
    )
    ws_agg = Workspace.objects.aggregate(
        total_workspaces=Count("id"),
        active_workspaces=Count("id", filter=Q(is_archived=False, is_suspended=False)),
        suspended_workspaces=Count("id", filter=Q(is_suspended=True)),
    )
    proj_agg = Project.objects.aggregate(
        total_projects=Count("id"),
        active_projects=Count("id", filter=Q(status=Project.Status.ACTIVE)),
    )
    return {
        **user_agg,
        **ws_agg,
        **proj_agg,
        "total_tasks": Task.objects.count(),
        "total_audit_events": AuditLog.objects.count(),
    }


@transaction.atomic
def suspend_user(*, actor: User, target_user: User, reason: str = "", request=None) -> User:
    if actor.id == target_user.id:
        raise ValidationError({"detail": "Platform administrators cannot suspend themselves."})
    target_user.is_suspended = True
    target_user.suspended_at = timezone.now()
    target_user.suspended_reason = reason.strip()[:500]
    target_user.save(
        update_fields=["is_suspended", "suspended_at", "suspended_reason", "updated_at"]
    )

    _revoke_all_user_tokens(target_user)

    log_audit_event(
        action="platform.user_suspended",
        actor=actor,
        target_type="User",
        target_id=str(target_user.id),
        metadata={"email": target_user.email, "reason": target_user.suspended_reason},
        request=request,
    )
    return target_user


@transaction.atomic
def reactivate_user(*, actor: User, target_user: User, request=None) -> User:
    target_user.is_suspended = False
    target_user.suspended_at = None
    target_user.suspended_reason = ""
    target_user.save(
        update_fields=["is_suspended", "suspended_at", "suspended_reason", "updated_at"]
    )

    log_audit_event(
        action="platform.user_reactivated",
        actor=actor,
        target_type="User",
        target_id=str(target_user.id),
        metadata={"email": target_user.email},
        request=request,
    )
    return target_user


@transaction.atomic
def suspend_workspace(
    *, actor: User, workspace: Workspace, reason: str = "", request=None
) -> Workspace:
    workspace.is_suspended = True
    workspace.suspended_at = timezone.now()
    workspace.suspended_reason = reason.strip()[:500]
    workspace.save(
        update_fields=["is_suspended", "suspended_at", "suspended_reason", "updated_at"]
    )
    log_audit_event(
        action="platform.workspace_suspended",
        actor=actor,
        workspace_id=workspace.id,
        target_type="Workspace",
        target_id=str(workspace.id),
        metadata={"name": workspace.name, "reason": workspace.suspended_reason},
        request=request,
    )
    return workspace


@transaction.atomic
def reactivate_workspace(*, actor: User, workspace: Workspace, request=None) -> Workspace:
    workspace.is_suspended = False
    workspace.suspended_at = None
    workspace.suspended_reason = ""
    workspace.save(
        update_fields=["is_suspended", "suspended_at", "suspended_reason", "updated_at"]
    )
    log_audit_event(
        action="platform.workspace_reactivated",
        actor=actor,
        workspace_id=workspace.id,
        target_type="Workspace",
        target_id=str(workspace.id),
        metadata={"name": workspace.name},
        request=request,
    )
    return workspace
