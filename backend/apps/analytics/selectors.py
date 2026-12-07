from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.projects.models import Project
from apps.tasks.models import Task
from apps.workspaces.models import Workspace, WorkspaceMember


def get_workspace_analytics(*, workspace: Workspace, user, project_id: str | None = None) -> dict:
    """Compute real database-backed analytics for a workspace (optionally scoped to one project)."""
    today = timezone.localdate()
    seven_days_ago = timezone.now() - timedelta(days=7)

    projects_qs = Project.objects.filter(workspace=workspace)
    tasks_qs = Task.objects.filter(project__workspace=workspace)

    if project_id:
        project = projects_qs.filter(id=project_id).first()
        if project is None:
            raise NotFound("Project not found in this workspace.")
        projects_qs = projects_qs.filter(id=project.id)
        tasks_qs = tasks_qs.filter(project_id=project.id)

    project_agg = projects_qs.aggregate(
        total_projects=Count("id"),
        active_projects=Count("id", filter=Q(status=Project.Status.ACTIVE)),
        completed_projects=Count("id", filter=Q(status=Project.Status.COMPLETED)),
    )

    open_filter = ~Q(status__in=[Task.Status.DONE, Task.Status.CANCELLED])
    task_agg = tasks_qs.aggregate(
        total_tasks=Count("id", distinct=True),
        completed_tasks=Count("id", filter=Q(status=Task.Status.DONE), distinct=True),
        overdue_tasks=Count("id", filter=Q(due_date__lt=today) & open_filter, distinct=True),
        assigned_tasks=Count("id", filter=Q(assignee_links__isnull=False), distinct=True),
        my_assigned_tasks=Count("id", filter=Q(assignee_links__user=user), distinct=True),
        completed_last_7_days=Count(
            "id",
            filter=Q(status=Task.Status.DONE, completed_at__gte=seven_days_ago),
            distinct=True,
        ),
        created_last_7_days=Count(
            "id",
            filter=Q(created_at__gte=seven_days_ago),
            distinct=True,
        ),
    )

    total_tasks = task_agg["total_tasks"]
    completed_7d = task_agg["completed_last_7_days"]
    created_7d = task_agg["created_last_7_days"]
    if created_7d > 0:
        weekly_rate = round(min(100.0, (completed_7d / created_7d) * 100), 1)
    elif total_tasks > 0:
        weekly_rate = round((completed_7d / total_tasks) * 100, 1)
    else:
        weekly_rate = 0.0

    # Daily completions over last 7 days
    daily_trend = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        day_count = tasks_qs.filter(
            status=Task.Status.DONE,
            completed_at__date=day,
        ).count()
        daily_trend.append({"date": day.isoformat(), "completed": day_count})

    # Tasks grouped by status
    status_counts_raw = dict(
        tasks_qs.values("status").annotate(count=Count("id")).values_list("status", "count")
    )
    tasks_by_status = [
        {"status": s, "count": status_counts_raw.get(s, 0)}
        for s in Task.Status.values
    ]

    # Tasks grouped by priority
    priority_counts_raw = dict(
        tasks_qs.values("priority").annotate(count=Count("id")).values_list("priority", "count")
    )
    tasks_by_priority = [
        {"priority": p, "count": priority_counts_raw.get(p, 0)}
        for p in Task.Priority.values
    ]

    # Project progress breakdown (single annotated query)
    project_progress_qs = projects_qs.annotate(
        total_tasks=Count("tasks", distinct=True),
        completed_tasks=Count("tasks", filter=Q(tasks__status=Task.Status.DONE), distinct=True),
        overdue_tasks=Count(
            "tasks",
            filter=Q(tasks__due_date__lt=today)
            & ~Q(tasks__status__in=[Task.Status.DONE, Task.Status.CANCELLED]),
            distinct=True,
        ),
    ).order_by("-progress", "name")

    project_progress = [
        {
            "id": str(p.id),
            "key": p.key,
            "name": p.name,
            "status": p.status,
            "progress": p.progress,
            "total_tasks": p.total_tasks,
            "completed_tasks": p.completed_tasks,
            "overdue_tasks": p.overdue_tasks,
        }
        for p in project_progress_qs
    ]

    # Team workload breakdown (single annotated query across workspace members)
    task_scope = Q(user__task_assignments__task__project__workspace=workspace)
    if project_id:
        task_scope &= Q(user__task_assignments__task__project_id=project_id)

    members_qs = (
        WorkspaceMember.objects.filter(workspace=workspace)
        .select_related("user")
        .annotate(
            assigned_total=Count("user__task_assignments__task", filter=task_scope, distinct=True),
            in_progress=Count(
                "user__task_assignments__task",
                filter=task_scope
                & Q(user__task_assignments__task__status=Task.Status.IN_PROGRESS),
                distinct=True,
            ),
            completed=Count(
                "user__task_assignments__task",
                filter=task_scope & Q(user__task_assignments__task__status=Task.Status.DONE),
                distinct=True,
            ),
            overdue=Count(
                "user__task_assignments__task",
                filter=task_scope
                & Q(user__task_assignments__task__due_date__lt=today)
                & ~Q(
                    user__task_assignments__task__status__in=[
                        Task.Status.DONE,
                        Task.Status.CANCELLED,
                    ]
                ),
                distinct=True,
            ),
        )
        .order_by("-assigned_total", "user__email")
    )

    team_workload = [
        {
            "user_id": str(m.user_id),
            "name": m.user.full_name or m.user.email,
            "email": m.user.email,
            "role": m.role,
            "assigned_total": m.assigned_total,
            "in_progress": m.in_progress,
            "completed": m.completed,
            "overdue": m.overdue,
        }
        for m in members_qs
    ]

    return {
        "workspace_id": str(workspace.id),
        "summary": {
            "total_projects": project_agg["total_projects"],
            "active_projects": project_agg["active_projects"],
            "completed_projects": project_agg["completed_projects"],
            "total_tasks": total_tasks,
            "completed_tasks": task_agg["completed_tasks"],
            "overdue_tasks": task_agg["overdue_tasks"],
            "assigned_tasks": task_agg["assigned_tasks"],
            "my_assigned_tasks": task_agg["my_assigned_tasks"],
            "weekly_completion_rate": weekly_rate,
            "completed_last_7_days": completed_7d,
        },
        "weekly_trend": daily_trend,
        "tasks_by_status": tasks_by_status,
        "tasks_by_priority": tasks_by_priority,
        "project_progress": project_progress,
        "team_workload": team_workload,
    }


def get_personal_analytics(*, user) -> dict:
    """Compute isolated productivity analytics strictly for a user's personal projects."""
    today = timezone.localdate()
    seven_days_ago = timezone.now() - timedelta(days=7)

    projects_qs = Project.objects.filter(is_personal=True, personal_owner=user)
    tasks_qs = Task.objects.filter(project__is_personal=True, project__personal_owner=user)

    project_agg = projects_qs.aggregate(
        total_projects=Count("id"),
        active_projects=Count("id", filter=Q(status=Project.Status.ACTIVE)),
        completed_projects=Count("id", filter=Q(status=Project.Status.COMPLETED)),
    )
    open_filter = ~Q(status__in=[Task.Status.DONE, Task.Status.CANCELLED])
    task_agg = tasks_qs.aggregate(
        total_tasks=Count("id"),
        completed_tasks=Count("id", filter=Q(status=Task.Status.DONE)),
        overdue_tasks=Count("id", filter=Q(due_date__lt=today) & open_filter),
        completed_last_7_days=Count(
            "id", filter=Q(status=Task.Status.DONE, completed_at__gte=seven_days_ago)
        ),
        created_last_7_days=Count("id", filter=Q(created_at__gte=seven_days_ago)),
    )

    total_tasks = task_agg["total_tasks"]
    completed_7d = task_agg["completed_last_7_days"]
    created_7d = task_agg["created_last_7_days"]
    weekly_rate = (
        round(min(100.0, (completed_7d / created_7d) * 100), 1)
        if created_7d > 0
        else (round((completed_7d / total_tasks) * 100, 1) if total_tasks > 0 else 0.0)
    )

    daily_trend = [
        {
            "date": (today - timedelta(days=offset)).isoformat(),
            "completed": tasks_qs.filter(
                status=Task.Status.DONE, completed_at__date=today - timedelta(days=offset)
            ).count(),
        }
        for offset in range(6, -1, -1)
    ]

    status_raw = dict(
        tasks_qs.values("status").annotate(count=Count("id")).values_list("status", "count")
    )
    priority_raw = dict(
        tasks_qs.values("priority").annotate(count=Count("id")).values_list("priority", "count")
    )

    project_progress = [
        {
            "id": str(p.id),
            "key": p.key,
            "name": p.name,
            "status": p.status,
            "progress": p.progress,
            "total_tasks": p.total_tasks,
            "completed_tasks": p.completed_tasks,
            "overdue_tasks": p.overdue_tasks,
        }
        for p in projects_qs.annotate(
            total_tasks=Count("tasks", distinct=True),
            completed_tasks=Count(
                "tasks", filter=Q(tasks__status=Task.Status.DONE), distinct=True
            ),
            overdue_tasks=Count(
                "tasks",
                filter=Q(tasks__due_date__lt=today)
                & ~Q(tasks__status__in=[Task.Status.DONE, Task.Status.CANCELLED]),
                distinct=True,
            ),
        )
    ]

    return {
        "workspace_id": "personal",
        "summary": {
            "total_projects": project_agg["total_projects"],
            "active_projects": project_agg["active_projects"],
            "completed_projects": project_agg["completed_projects"],
            "total_tasks": total_tasks,
            "completed_tasks": task_agg["completed_tasks"],
            "overdue_tasks": task_agg["overdue_tasks"],
            "assigned_tasks": total_tasks,
            "my_assigned_tasks": total_tasks,
            "weekly_completion_rate": weekly_rate,
            "completed_last_7_days": completed_7d,
        },
        "weekly_trend": daily_trend,
        "tasks_by_status": [
            {"status": s, "count": status_raw.get(s, 0)} for s in Task.Status.values
        ],
        "tasks_by_priority": [
            {"priority": p, "count": priority_raw.get(p, 0)} for p in Task.Priority.values
        ],
        "project_progress": project_progress,
        "team_workload": [],
    }
