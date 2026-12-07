from collections import deque
from decimal import Decimal

from django.db import transaction
from django.db.models import Max, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.audit.services import log_audit_event
from apps.collaboration.realtime import broadcast_to_group, project_group_name
from apps.notifications.models import Notification
from apps.notifications.services import notify_user
from apps.projects.models import Project, ProjectMember
from apps.workspaces.models import Workspace, WorkspaceMember
from apps.workspaces.permissions import CONTRIBUTOR_ROLES

from .models import (
    Label,
    Task,
    TaskActivityLog,
    TaskAssignee,
    TaskDependency,
    TaskLabel,
    TimeEntry,
)
from .permissions import user_can_delete_task, user_can_edit_task_details


def _require_project_editable(project: Project) -> None:
    if project.workspace is not None:
        if project.workspace.is_archived:
            raise ValidationError({"detail": "Cannot modify tasks in an archived workspace."})
        if project.workspace.is_suspended:
            raise PermissionDenied("This workspace has been suspended.")
    if project.status == Project.Status.ARCHIVED:
        raise ValidationError({"detail": "Cannot modify tasks in an archived project."})


def _validate_task_dates(start_date, due_date) -> None:
    if start_date and due_date and due_date < start_date:
        raise ValidationError({"due_date": ["Due date cannot be earlier than start date."]})


def _recalculate_project_progress(project: Project) -> None:
    counts = project.tasks.exclude(status=Task.Status.CANCELLED)
    total = counts.count()
    if total == 0:
        progress = 0
    else:
        done = counts.filter(status=Task.Status.DONE).count()
        progress = round((done / total) * 100)
    if project.progress != progress:
        project.progress = progress
        project.save(update_fields=["progress", "updated_at"])


def _recalculate_actual_hours(task: Task) -> Decimal:
    total = task.time_entries.aggregate(total=Sum("hours"))["total"] or Decimal("0.00")
    task.actual_hours = total
    task.save(update_fields=["actual_hours", "updated_at"])
    return total


def _log_task_activity(task: Task, actor, action: str, details: dict | None = None) -> None:
    TaskActivityLog.objects.create(
        task=task,
        actor=actor,
        action=action,
        details=details or {},
    )


def _sync_assignees(
    task: Task,
    assignee_ids: list,
    actor,
    actor_membership: WorkspaceMember | None = None,
) -> None:
    unique_ids = list(dict.fromkeys(assignee_ids))
    if task.project.is_personal:
        if any(str(uid) != str(task.project.personal_owner_id) for uid in unique_ids):
            raise ValidationError(
                {"assignee_ids": ["Personal tasks can only be assigned to yourself."]}
            )
    elif unique_ids:
        # Enforce Member assignment policy: regular members cannot assign tasks to other users
        # unless project.settings["member_can_assign_tasks"] is explicitly enabled.
        if (
            actor_membership is not None
            and actor_membership.role == WorkspaceMember.Role.MEMBER
            and not task.project.settings.get("member_can_assign_tasks", False)
            and any(str(uid) != str(actor.id) for uid in unique_ids)
        ):
            raise PermissionDenied(
                "Members cannot assign tasks to other users unless permitted by project policy."
            )
        # Tasks can ONLY be assigned to team members added to this project
        # (or the project creator / assigned project manager).
        eligible_ids = set(
            ProjectMember.objects.filter(
                project_id=task.project_id,
                user_id__in=unique_ids,
            ).values_list("user_id", flat=True)
        )
        if task.project.created_by_id in unique_ids:
            eligible_ids.add(task.project.created_by_id)
        if task.project.manager_id in unique_ids:
            eligible_ids.add(task.project.manager_id)
        if len(eligible_ids) != len(unique_ids):
            raise ValidationError(
                {"assignee_ids": ["All assignees must be team members assigned to this project."]}
            )
    existing_ids = set(TaskAssignee.objects.filter(task=task).values_list("user_id", flat=True))
    unique_id_strs = {str(uid) for uid in unique_ids}
    if actor is not None and actor.id in existing_ids and str(actor.id) not in unique_id_strs:
        raise PermissionDenied(
            "You cannot remove yourself from an assigned task. "
            "Your assignment is only removed when you leave or are removed from the project."
        )

    TaskAssignee.objects.filter(task=task).exclude(user_id__in=unique_ids).delete()
    to_create = [
        TaskAssignee(task=task, user_id=uid, assigned_by=actor)
        for uid in unique_ids
        if uid not in existing_ids
    ]
    if to_create:
        TaskAssignee.objects.bulk_create(to_create)
        actor_name = actor.full_name or actor.email
        for link in TaskAssignee.objects.filter(
            task=task, user_id__in=[c.user_id for c in to_create]
        ).select_related("user"):
            notify_user(
                recipient=link.user,
                actor=actor,
                workspace=task.project.workspace,
                event_type=Notification.EventType.TASK_ASSIGNED,
                title=f'{actor_name} assigned you to "{task.title}"',
                message=f"Project: {task.project.name}",
                target_type="Task",
                target_id=str(task.id),
            )


def _sync_labels(task: Task, label_ids: list) -> None:
    unique_ids = list(dict.fromkeys(label_ids))
    if unique_ids:
        valid_ids = set(
            Label.objects.filter(
                workspace_id=task.project.workspace_id,
                id__in=unique_ids,
            ).values_list("id", flat=True)
        )
        if len(valid_ids) != len(unique_ids):
            raise ValidationError(
                {"label_ids": ["All labels must belong to this workspace."]}
            )
    TaskLabel.objects.filter(task=task).exclude(label_id__in=unique_ids).delete()
    existing_ids = set(TaskLabel.objects.filter(task=task).values_list("label_id", flat=True))
    to_create = [
        TaskLabel(task=task, label_id=lid)
        for lid in unique_ids
        if lid not in existing_ids
    ]
    if to_create:
        TaskLabel.objects.bulk_create(to_create)


@transaction.atomic
def create_label(
    *,
    workspace: Workspace,
    actor_membership: WorkspaceMember,
    name: str,
    color: str = "#3b82f6",
) -> Label:
    if workspace.is_archived:
        raise ValidationError({"detail": "Cannot create labels in an archived workspace."})
    if actor_membership.role not in CONTRIBUTOR_ROLES:
        raise PermissionDenied("Guests cannot create labels.")
    cleaned = name.strip()
    if Label.objects.filter(workspace=workspace, name__iexact=cleaned).exists():
        raise ValidationError({"name": ["A label with this name already exists in workspace."]})
    return Label.objects.create(workspace=workspace, name=cleaned, color=color)


@transaction.atomic
def create_task(
    *,
    project: Project,
    actor_membership: WorkspaceMember | None,
    title: str,
    description: str = "",
    status: str = Task.Status.TODO,
    priority: str = Task.Priority.MEDIUM,
    parent_task_id=None,
    start_date=None,
    due_date=None,
    estimated_hours=None,
    assignee_ids: list | None = None,
    label_ids: list | None = None,
    actor_user=None,
    request=None,
) -> Task:
    _require_project_editable(project)
    user = actor_user or (actor_membership.user if actor_membership else None)
    if project.is_personal:
        if user is None or project.personal_owner_id != user.id:
            raise PermissionDenied("You cannot create tasks in this personal project.")
    else:
        if actor_membership is None or actor_membership.role not in CONTRIBUTOR_ROLES:
            raise PermissionDenied("Guests cannot create tasks.")
        if (
            actor_membership.role == WorkspaceMember.Role.MEMBER
            and not project.settings.get(
                "member_can_create_tasks",
                project.workspace.settings.get("member_can_create_tasks", True),
            )
        ):
            raise PermissionDenied("Members are not permitted to create tasks in this project.")

    cleaned_title = title.strip()
    if not cleaned_title:
        raise ValidationError({"title": ["Task title cannot be blank."]})
    _validate_task_dates(start_date, due_date)

    parent_task = None
    if parent_task_id is not None:
        parent_task = Task.objects.filter(id=parent_task_id, project=project).first()
        if parent_task is None:
            raise ValidationError({"parent_task_id": ["Parent task must belong to this project."]})

    max_pos = (
        Task.objects.filter(project=project, status=status).aggregate(m=Max("position"))["m"]
    )
    next_position = 0 if max_pos is None else max_pos + 1

    task = Task.objects.create(
        project=project,
        parent_task=parent_task,
        title=cleaned_title,
        description=description.strip(),
        status=status,
        priority=priority,
        position=next_position,
        reporter=user,
        start_date=start_date,
        due_date=due_date,
        estimated_hours=estimated_hours,
        completed_at=timezone.now() if status == Task.Status.DONE else None,
    )

    if assignee_ids:
        _sync_assignees(task, assignee_ids, user, actor_membership=actor_membership)
    if label_ids:
        _sync_labels(task, label_ids)

    _recalculate_project_progress(project)
    _log_task_activity(task, user, "task.created", {"title": task.title})
    log_audit_event(
        action="task.created",
        actor=user,
        workspace_id=project.workspace_id,
        target_type="Task",
        target_id=str(task.id),
        metadata={"project_id": str(project.id), "title": task.title},
        request=request,
    )
    broadcast_to_group(
        project_group_name(project.id),
        "task.updated",
        {"task_id": str(task.id), "action": "created"},
    )
    return task


@transaction.atomic
def update_task(
    *,
    task: Task,
    actor_membership: WorkspaceMember | None,
    data: dict,
    actor_user=None,
    request=None,
) -> Task:
    _require_project_editable(task.project)
    user = actor_user or (actor_membership.user if actor_membership else None)
    if task.project.is_personal:
        if user is None or task.project.personal_owner_id != user.id:
            raise PermissionDenied("You cannot edit this personal task.")
    elif actor_membership is None or actor_membership.role not in CONTRIBUTOR_ROLES:
        raise PermissionDenied("Guests cannot edit tasks.")

    detail_fields = set(data.keys()) - {"status", "position"}
    if detail_fields and not user_can_edit_task_details(task, actor_membership, user=user):
        raise PermissionDenied(
            "Only the task creator, workspace owner, or project manager can change task details."
        )

    new_start = data.get("start_date", task.start_date)
    new_due = data.get("due_date", task.due_date)
    _validate_task_dates(new_start, new_due)

    updated_fields: list[str] = []
    changes: dict = {}

    if "title" in data:
        cleaned = data["title"].strip()
        if not cleaned:
            raise ValidationError({"title": ["Task title cannot be blank."]})
        if cleaned != task.title:
            changes["title"] = {"from": task.title, "to": cleaned}
            task.title = cleaned
            updated_fields.append("title")

    if "description" in data:
        task.description = data["description"].strip()
        updated_fields.append("description")

    old_status = task.status
    for field in ("status", "priority", "position", "start_date", "due_date", "estimated_hours"):
        if field in data:
            old_val = getattr(task, field)
            new_val = data[field]
            if old_val != new_val:
                changes[field] = {"from": str(old_val), "to": str(new_val)}
            setattr(task, field, new_val)
            updated_fields.append(field)

    if "parent_task_id" in data:
        pid = data["parent_task_id"]
        if pid is None:
            task.parent_task = None
        else:
            if str(pid) == str(task.id):
                raise ValidationError({"parent_task_id": ["A task cannot be its own parent."]})
            parent = Task.objects.filter(id=pid, project=task.project).first()
            if parent is None:
                raise ValidationError(
                    {"parent_task_id": ["Parent task must belong to this project."]}
                )
            task.parent_task = parent
        updated_fields.append("parent_task")

    if "status" in data:
        task.completed_at = timezone.now() if data["status"] == Task.Status.DONE else None
        updated_fields.append("completed_at")

    if updated_fields:
        task.save(update_fields=[*set(updated_fields), "updated_at"])

    if "assignee_ids" in data:
        _sync_assignees(task, data["assignee_ids"], user, actor_membership=actor_membership)
        changes["assignees_updated"] = True

    if "label_ids" in data:
        _sync_labels(task, data["label_ids"])
        changes["labels_updated"] = True

    if "status" in data:
        _recalculate_project_progress(task.project)
        if data["status"] == Task.Status.DONE and old_status != Task.Status.DONE and user:
            actor_name = user.full_name or user.email
            _log_task_activity(
                task,
                user,
                "task.completed",
                {"completed_by": actor_name, "completed_by_email": user.email},
            )
            log_audit_event(
                action="task.completed",
                actor=user,
                workspace_id=task.project.workspace_id,
                target_type="Task",
                target_id=str(task.id),
                metadata={
                    "project_id": str(task.project_id),
                    "title": task.title,
                    "completed_by": actor_name,
                },
                request=request,
            )
            if task.reporter:
                notify_user(
                    recipient=task.reporter,
                    actor=user,
                    workspace=task.project.workspace,
                    event_type=Notification.EventType.TASK_COMPLETED,
                    title=f'{actor_name} completed "{task.title}"',
                    target_type="Task",
                    target_id=str(task.id),
                )

    if changes:
        _log_task_activity(task, user, "task.updated", changes)
        broadcast_to_group(
            project_group_name(task.project_id),
            "task.updated",
            {"task_id": str(task.id), "action": "updated"},
        )
    return task


@transaction.atomic
def delete_task(*, task: Task, actor_membership: WorkspaceMember, request=None) -> None:
    _require_project_editable(task.project)
    if not user_can_delete_task(task, actor_membership):
        raise PermissionDenied("You do not have permission to delete this task.")

    project = task.project
    task_id = str(task.id)
    title = task.title
    task.delete()
    _recalculate_project_progress(project)

    log_audit_event(
        action="task.deleted",
        actor=actor_membership.user,
        workspace_id=project.workspace_id,
        target_type="Task",
        target_id=task_id,
        metadata={"project_id": str(project.id), "title": title},
        request=request,
    )


@transaction.atomic
def duplicate_task(*, task: Task, actor_membership: WorkspaceMember, request=None) -> Task:
    assignee_ids = list(task.assignee_links.values_list("user_id", flat=True))
    label_ids = list(task.label_links.values_list("label_id", flat=True))
    return create_task(
        project=task.project,
        actor_membership=actor_membership,
        title=f"{task.title} (Copy)"[:255],
        description=task.description,
        status=Task.Status.TODO,
        priority=task.priority,
        parent_task_id=task.parent_task_id,
        start_date=task.start_date,
        due_date=task.due_date,
        estimated_hours=task.estimated_hours,
        assignee_ids=assignee_ids,
        label_ids=label_ids,
        request=request,
    )


def _would_create_cycle(task_id, depends_on_id) -> bool:
    """Return True if adding edge (task -> depends_on) introduces a cycle."""
    visited = set()
    queue = deque([depends_on_id])
    while queue:
        current = queue.popleft()
        if current == task_id:
            return True
        if current in visited:
            continue
        visited.add(current)
        next_ids = TaskDependency.objects.filter(task_id=current).values_list(
            "depends_on_id", flat=True
        )
        queue.extend(next_ids)
    return False


@transaction.atomic
def add_dependency(
    *, task: Task, depends_on_id, actor_membership: WorkspaceMember
) -> TaskDependency:
    _require_project_editable(task.project)
    if actor_membership.role not in CONTRIBUTOR_ROLES:
        raise PermissionDenied("Guests cannot modify task dependencies.")

    if str(depends_on_id) == str(task.id):
        raise ValidationError({"depends_on_id": ["A task cannot depend on itself."]})

    prerequisite = Task.objects.filter(id=depends_on_id, project=task.project).first()
    if prerequisite is None:
        raise ValidationError(
            {"depends_on_id": ["Dependency task must belong to the same project."]}
        )

    if TaskDependency.objects.filter(task=task, depends_on=prerequisite).exists():
        raise ValidationError({"depends_on_id": ["This dependency already exists."]})

    if _would_create_cycle(task.id, prerequisite.id):
        raise ValidationError({"depends_on_id": ["Circular task dependency is not allowed."]})

    dep = TaskDependency.objects.create(task=task, depends_on=prerequisite)
    _log_task_activity(
        task,
        actor_membership.user,
        "task.dependency_added",
        {"depends_on_id": str(prerequisite.id), "depends_on_title": prerequisite.title},
    )
    return dep


@transaction.atomic
def log_time_entry(
    *,
    task: Task,
    actor_membership: WorkspaceMember,
    hours: Decimal,
    logged_date=None,
    note: str = "",
) -> TimeEntry:
    _require_project_editable(task.project)
    if actor_membership.role not in CONTRIBUTOR_ROLES:
        raise PermissionDenied("Guests cannot log time.")

    entry = TimeEntry.objects.create(
        task=task,
        user=actor_membership.user,
        hours=hours,
        logged_date=logged_date or timezone.localdate(),
        note=note.strip(),
    )
    _recalculate_actual_hours(task)
    _log_task_activity(
        task,
        actor_membership.user,
        "task.time_logged",
        {"hours": str(hours), "note": entry.note},
    )
    return entry


@transaction.atomic
def delete_time_entry(
    *,
    task: Task,
    entry: TimeEntry,
    actor_membership: WorkspaceMember,
) -> None:
    _require_project_editable(task.project)
    if entry.task_id != task.id:
        raise ValidationError({"detail": "Time entry does not belong to this task."})
    if entry.user_id != actor_membership.user_id and actor_membership.role not in {
        WorkspaceMember.Role.OWNER,
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.PROJECT_MANAGER,
    }:
        raise PermissionDenied("You can only delete your own time entries.")

    entry.delete()
    _recalculate_actual_hours(task)


@transaction.atomic
def bulk_operate_tasks(
    *,
    project: Project,
    actor_membership: WorkspaceMember,
    task_ids: list,
    action: str,
    status: str | None = None,
    priority: str | None = None,
    assignee_id=None,
    request=None,
) -> int:
    _require_project_editable(project)
    if actor_membership.role not in CONTRIBUTOR_ROLES:
        raise PermissionDenied("Guests cannot perform bulk task operations.")

    tasks = list(Task.objects.filter(project=project, id__in=task_ids))
    if len(tasks) != len(set(task_ids)):
        raise ValidationError({"task_ids": ["All tasks must belong to this project."]})

    if action == "delete":
        for t in tasks:
            if not user_can_delete_task(t, actor_membership):
                raise PermissionDenied("You do not have permission to delete one or more tasks.")
        Task.objects.filter(id__in=[t.id for t in tasks]).delete()
        _recalculate_project_progress(project)
        return len(tasks)

    if action == "update":
        for t in tasks:
            patch_data = {}
            if status is not None:
                patch_data["status"] = status
            if priority is not None:
                patch_data["priority"] = priority
            if patch_data:
                update_task(
                    task=t,
                    actor_membership=actor_membership,
                    data=patch_data,
                    request=request,
                )
            if assignee_id is not None:
                if not user_can_edit_task_details(t, actor_membership, user=actor_membership.user):
                    raise PermissionDenied(
                        "Only the task creator, workspace owner, or project manager "
                        "can change task assignees."
                    )
                current_ids = list(t.assignee_links.values_list("user_id", flat=True))
                if assignee_id not in current_ids:
                    _sync_assignees(
                        t,
                        [*current_ids, assignee_id],
                        actor_membership.user,
                        actor_membership=actor_membership,
                    )
        return len(tasks)

    raise ValidationError({"action": ["Unsupported bulk action."]})
