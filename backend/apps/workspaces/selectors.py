from uuid import UUID

from django.db.models import Count, OuterRef, QuerySet, Subquery
from django.utils import timezone

from apps.audit.models import AuditLog

from .models import Workspace, WorkspaceInvitation, WorkspaceMember


def list_user_workspaces(
    *,
    user,
    is_archived: bool | None = None,
    search: str | None = None,
) -> QuerySet[Workspace]:
    """Return only workspaces the authenticated user belongs to, annotated with role & count."""
    role_subquery = WorkspaceMember.objects.filter(
        workspace=OuterRef("pk"),
        user=user,
    ).values("role")[:1]

    qs = (
        Workspace.objects.filter(memberships__user=user)
        .annotate(
            current_user_role=Subquery(role_subquery),
            member_count=Count("memberships", distinct=True),
        )
        .distinct()
    )
    if is_archived is not None:
        qs = qs.filter(is_archived=is_archived)
    if search:
        qs = qs.filter(name__icontains=search.strip())
    return qs.order_by("-created_at")


def get_workspace_membership(*, workspace_id: UUID | str, user) -> WorkspaceMember | None:
    """Resolve active membership for user in a specific workspace (tenant isolation gate)."""
    try:
        parsed_id = UUID(str(workspace_id))
    except (ValueError, TypeError):
        return None

    return (
        WorkspaceMember.objects.select_related("workspace", "user", "user__profile")
        .filter(workspace_id=parsed_id, user=user)
        .first()
    )


def get_workspace_for_user(*, workspace_id: UUID | str, user) -> Workspace | None:
    """Return workspace annotated with current_user_role and member_count if user is a member."""
    try:
        parsed_id = UUID(str(workspace_id))
    except (ValueError, TypeError):
        return None
    return list_user_workspaces(user=user).filter(id=parsed_id).first()


def list_workspace_members(*, workspace: Workspace) -> QuerySet[WorkspaceMember]:
    return (
        WorkspaceMember.objects.filter(workspace=workspace)
        .select_related("user", "user__profile", "invited_by")
        .order_by("joined_at")
    )


def list_workspace_invitations(
    *,
    workspace: Workspace,
    status: str | None = None,
) -> QuerySet[WorkspaceInvitation]:
    qs = WorkspaceInvitation.objects.filter(workspace=workspace).select_related("invited_by")
    if status:
        qs = qs.filter(status=status)
    return qs


def list_user_pending_invitations(*, user) -> QuerySet[WorkspaceInvitation]:
    return (
        WorkspaceInvitation.objects.filter(
            email=user.email.lower(),
            status=WorkspaceInvitation.Status.PENDING,
            expires_at__gt=timezone.now(),
            workspace__is_archived=False,
        )
        .select_related("workspace", "invited_by")
        .order_by("-created_at")
    )


def list_workspace_activity(*, workspace: Workspace) -> QuerySet[AuditLog]:
    return (
        AuditLog.objects.filter(workspace_id=workspace.id)
        .select_related("actor")
        .order_by("-created_at")
    )
