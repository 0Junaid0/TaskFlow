from uuid import UUID

from django.db.models import Count, Prefetch, Q, QuerySet
from django.utils import timezone

from apps.projects.models import Project
from apps.workspaces.models import Workspace

from .models import Label, Task, TaskActivityLog, TaskAssignee, TaskDependency, TaskLabel, TimeEntry

ALLOWED_TASK_ORDERINGS = {
    "position",
    "-position",
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "due_date",
    "-due_date",
    "priority",
    "-priority",
    "status",
    "-status",
    "title",
    "-title",
}


def _with_task_relations(qs: QuerySet[Task]) -> QuerySet[Task]:
    return (
        qs.select_related(
            "project",
            "project__workspace",
            "reporter",
            "reporter__profile",
            "parent_task",
        )
        .prefetch_related(
            Prefetch(
                "assignee_links",
                queryset=TaskAssignee.objects.select_related("user", "user__profile"),
            ),
            Prefetch("label_links", queryset=TaskLabel.objects.select_related("label")),
            Prefetch("dependencies", queryset=TaskDependency.objects.select_related("depends_on")),
        )
        .annotate(subtask_count=Count("subtasks", distinct=True))
    )


def list_project_tasks(
    *,
    project: Project,
    status: str | None = None,
    priority: str | None = None,
    assignee_id: str | None = None,
    label_id: str | None = None,
    parent_task_id: str | None = None,
    top_level_only: bool = False,
    due_before: str | None = None,
    due_after: str | None = None,
    is_overdue: bool | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[Task]:
    qs = _with_task_relations(Task.objects.filter(project=project))

    if status:
        qs = qs.filter(status=status)
    if priority:
        qs = qs.filter(priority=priority)
    if assignee_id:
        qs = qs.filter(assignee_links__user_id=assignee_id)
    if label_id:
        qs = qs.filter(label_links__label_id=label_id)
    if parent_task_id:
        qs = qs.filter(parent_task_id=parent_task_id)
    elif top_level_only:
        qs = qs.filter(parent_task__isnull=True)
    if due_before:
        qs = qs.filter(due_date__lte=due_before)
    if due_after:
        qs = qs.filter(due_date__gte=due_after)
    if is_overdue:
        qs = qs.filter(due_date__lt=timezone.localdate()).exclude(
            status__in=[Task.Status.DONE, Task.Status.CANCELLED]
        )
    if search:
        term = search.strip()
        qs = qs.filter(Q(title__icontains=term) | Q(description__icontains=term))

    qs = qs.distinct()
    if ordering and ordering in ALLOWED_TASK_ORDERINGS:
        qs = qs.order_by(ordering)
    else:
        qs = qs.order_by("position", "-created_at")
    return qs


def get_task_by_id(*, task_id: UUID | str) -> Task | None:
    try:
        parsed_id = UUID(str(task_id))
    except (ValueError, TypeError):
        return None
    return _with_task_relations(Task.objects.filter(id=parsed_id)).first()


def list_workspace_labels(*, workspace: Workspace) -> QuerySet[Label]:
    return Label.objects.filter(workspace=workspace).order_by("name")


def list_task_time_entries(*, task: Task) -> QuerySet[TimeEntry]:
    return TimeEntry.objects.filter(task=task).select_related("user", "user__profile")


def list_task_activity(*, task: Task) -> QuerySet[TaskActivityLog]:
    return TaskActivityLog.objects.filter(task=task).select_related("actor")
