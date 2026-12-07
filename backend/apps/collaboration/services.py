import re

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.notifications.models import Notification
from apps.notifications.services import notify_user
from apps.projects.models import Project, ProjectMember
from apps.tasks.models import Task, TaskActivityLog
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.permissions import CONTRIBUTOR_ROLES, MANAGER_ROLES

from .models import TaskAttachment, TaskComment
from .realtime import broadcast_to_group, project_group_name

MAX_ATTACHMENT_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_ATTACHMENT_EXTENSIONS = {
    "pdf",
    "png",
    "jpg",
    "jpeg",
    "webp",
    "gif",
    "txt",
    "md",
    "csv",
    "doc",
    "docx",
    "xls",
    "xlsx",
    "zip",
}

MENTION_EMAIL_REGEX = re.compile(r"@([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")


def _require_task_writable(task: Task) -> None:
    if task.project.workspace is not None:
        if task.project.workspace.is_archived:
            raise ValidationError({"detail": "Workspace is archived."})
        if task.project.workspace.is_suspended:
            raise PermissionDenied("This workspace has been suspended.")
    if task.project.status == Project.Status.ARCHIVED:
        raise ValidationError({"detail": "Project is archived."})


def _resolve_mentioned_workspace_users(task: Task, body: str) -> list:
    raw_emails = {m.lower() for m in MENTION_EMAIL_REGEX.findall(body)}
    if not raw_emails:
        return []
    memberships = WorkspaceMember.objects.select_related("user").filter(
        workspace_id=task.project.workspace_id,
        user__email__in=raw_emails,
    )
    return [m.user for m in memberships]


@transaction.atomic
def create_comment(*, task: Task, actor_membership: WorkspaceMember, body: str) -> TaskComment:
    _require_task_writable(task)
    workspace = task.project.workspace

    if actor_membership.role == WorkspaceMember.Role.GUEST:
        pm = ProjectMember.objects.filter(
            project=task.project, user=actor_membership.user
        ).first()
        default_allow = workspace.settings.get("allow_guest_comments", True)
        guest_allowed = pm.can_comment if pm is not None else default_allow
        if not guest_allowed or not default_allow:
            raise PermissionDenied("Guest comments are disabled for this project or workspace.")

    cleaned = body.strip()
    if not cleaned:
        raise ValidationError({"body": ["Comment cannot be empty."]})

    comment = TaskComment.objects.create(
        task=task,
        author=actor_membership.user,
        body=cleaned,
    )

    mentioned_users = _resolve_mentioned_workspace_users(task, cleaned)
    if mentioned_users:
        comment.mentions.set(mentioned_users)

    TaskActivityLog.objects.create(
        task=task,
        actor=actor_membership.user,
        action="task.comment_added",
        details={"comment_id": str(comment.id)},
    )

    broadcast_to_group(
        project_group_name(task.project_id),
        "comment.created",
        {"task_id": str(task.id), "comment_id": str(comment.id)},
    )

    actor_name = actor_membership.user.full_name or actor_membership.user.email
    notified_ids = {actor_membership.user_id}

    for user in mentioned_users:
        if user.id in notified_ids:
            continue
        notified_ids.add(user.id)
        notify_user(
            recipient=user,
            actor=actor_membership.user,
            workspace=workspace,
            event_type=Notification.EventType.USER_MENTIONED,
            title=f"{actor_name} mentioned you on \"{task.title}\"",
            message=cleaned[:300],
            target_type="Task",
            target_id=str(task.id),
        )

    watcher_users = [link.user for link in task.assignee_links.select_related("user")]
    if task.reporter:
        watcher_users.append(task.reporter)
    for user in watcher_users:
        if user.id in notified_ids:
            continue
        notified_ids.add(user.id)
        notify_user(
            recipient=user,
            actor=actor_membership.user,
            workspace=workspace,
            event_type=Notification.EventType.NEW_COMMENT,
            title=f"New comment on \"{task.title}\"",
            message=f"{actor_name}: {cleaned[:260]}",
            target_type="Task",
            target_id=str(task.id),
        )

    return comment


@transaction.atomic
def update_comment(
    *, comment: TaskComment, actor_membership: WorkspaceMember, body: str
) -> TaskComment:
    _require_task_writable(comment.task)
    if comment.author_id != actor_membership.user_id:
        raise PermissionDenied("You can only edit your own comments.")
    cleaned = body.strip()
    if not cleaned:
        raise ValidationError({"body": ["Comment cannot be empty."]})
    comment.body = cleaned
    comment.is_edited = True
    comment.save(update_fields=["body", "is_edited", "updated_at"])
    mentioned_users = _resolve_mentioned_workspace_users(comment.task, cleaned)
    comment.mentions.set(mentioned_users)
    return comment


@transaction.atomic
def delete_comment(*, comment: TaskComment, actor_membership: WorkspaceMember) -> None:
    _require_task_writable(comment.task)
    is_author = comment.author_id == actor_membership.user_id
    if not is_author and actor_membership.role not in MANAGER_ROLES:
        raise PermissionDenied("You do not have permission to delete this comment.")
    comment.delete()


@transaction.atomic
def upload_attachment(
    *, task: Task, actor_membership: WorkspaceMember, uploaded_file
) -> TaskAttachment:
    _require_task_writable(task)
    if actor_membership.role not in CONTRIBUTOR_ROLES:
        pm = ProjectMember.objects.filter(
            project=task.project, user=actor_membership.user
        ).first()
        if not (pm and pm.can_upload_attachments):
            raise PermissionDenied("Guests are not permitted to upload attachments.")

    if uploaded_file.size > MAX_ATTACHMENT_SIZE_BYTES:
        raise ValidationError({"file": ["Attachment must be 10 MB or smaller."]})

    original_name = getattr(uploaded_file, "name", "attachment")
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if ext not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValidationError({"file": [f"File type '.{ext}' is not permitted."]})

    attachment = TaskAttachment.objects.create(
        task=task,
        uploader=actor_membership.user,
        file=uploaded_file,
        original_name=original_name[:255],
        content_type=(getattr(uploaded_file, "content_type", "") or "")[:120],
        file_size=uploaded_file.size,
    )

    TaskActivityLog.objects.create(
        task=task,
        actor=actor_membership.user,
        action="task.attachment_added",
        details={"attachment_id": str(attachment.id), "file_name": attachment.original_name},
    )
    broadcast_to_group(
        project_group_name(task.project_id),
        "task.updated",
        {"task_id": str(task.id)},
    )
    return attachment


@transaction.atomic
def delete_attachment(*, attachment: TaskAttachment, actor_membership: WorkspaceMember) -> None:
    _require_task_writable(attachment.task)
    is_uploader = attachment.uploader_id == actor_membership.user_id
    if not is_uploader and actor_membership.role not in MANAGER_ROLES:
        raise PermissionDenied("You do not have permission to delete this attachment.")
    attachment.file.delete(save=False)
    attachment.delete()
