from uuid import UUID

from django.db.models import Count, Q, QuerySet

from apps.audit.models import AuditLog
from apps.workspaces.models import Workspace, WorkspaceMember
from apps.workspaces.permissions import ADMIN_ROLES

from .models import Project, ProjectInvitation, ProjectMember

ALLOWED_PROJECT_ORDERINGS = {
    "created_at",
    "-created_at",
    "name",
    "-name",
    "deadline",
    "-deadline",
    "priority",
    "-priority",
    "progress",
    "-progress",
}


def list_workspace_projects(
    *,
    workspace: Workspace,
    membership: WorkspaceMember | None = None,
    status: str | None = None,
    priority: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
    include_archived: bool = False,
) -> QuerySet[Project]:
    qs = (
        Project.objects.filter(workspace=workspace, is_personal=False)
        .select_related("manager", "manager__profile", "created_by")
        .annotate(member_count=Count("memberships", distinct=True))
    )

    # Strict project-scoped visibility:
    # - Workspace Owner and Admin see all workspace projects.
    # - Project Managers, Members, and Guests ONLY see projects they are explicitly added to
    #   (or created / manage). Removing a user from ProjectMember immediately revokes access.
    if membership is not None and membership.role not in ADMIN_ROLES:
        qs = qs.filter(
            Q(memberships__user=membership.user)
            | Q(created_by=membership.user)
            | Q(manager=membership.user)
        )

    if status:
        qs = qs.filter(status=status)
    elif not include_archived:
        qs = qs.exclude(status=Project.Status.ARCHIVED)

    if priority:
        qs = qs.filter(priority=priority)

    if search:
        term = search.strip()
        qs = qs.filter(
            Q(name__icontains=term) | Q(key__icontains=term) | Q(description__icontains=term)
        )

    qs = qs.distinct()
    if ordering and ordering in ALLOWED_PROJECT_ORDERINGS:
        qs = qs.order_by(ordering)
    else:
        qs = qs.order_by("-created_at")

    return qs


def list_personal_projects(
    *,
    user,
    status: str | None = None,
    priority: str | None = None,
    search: str | None = None,
    include_archived: bool = False,
) -> QuerySet[Project]:
    qs = (
        Project.objects.filter(is_personal=True, personal_owner=user)
        .select_related("manager", "created_by")
        .annotate(member_count=Count("memberships", distinct=True))
    )
    if status:
        qs = qs.filter(status=status)
    elif not include_archived:
        qs = qs.exclude(status=Project.Status.ARCHIVED)
    if priority:
        qs = qs.filter(priority=priority)
    if search:
        term = search.strip()
        qs = qs.filter(Q(name__icontains=term) | Q(key__icontains=term))
    return qs.order_by("-created_at")


def get_project_by_id(*, project_id: UUID | str) -> Project | None:
    try:
        parsed_id = UUID(str(project_id))
    except (ValueError, TypeError):
        return None
    return (
        Project.objects.select_related(
            "workspace", "personal_owner", "manager", "manager__profile", "created_by"
        )
        .annotate(member_count=Count("memberships", distinct=True))
        .filter(id=parsed_id)
        .first()
    )


def list_project_members(*, project: Project) -> QuerySet[ProjectMember]:
    return (
        ProjectMember.objects.filter(project=project)
        .select_related("user", "user__profile", "added_by")
        .order_by("created_at")
    )


def list_project_invitations(*, project: Project) -> QuerySet[ProjectInvitation]:
    return ProjectInvitation.objects.filter(project=project).select_related("invited_by")


def list_project_activity(*, project: Project) -> QuerySet[AuditLog]:
    return (
        AuditLog.objects.filter(
            workspace_id=project.workspace_id,
            target_type="Project",
            target_id=str(project.id),
        )
        .select_related("actor")
        .order_by("-created_at")
    )
