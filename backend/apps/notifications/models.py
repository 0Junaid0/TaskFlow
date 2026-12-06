from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimeStampedModel
from apps.workspaces.models import Workspace


class Notification(UUIDTimeStampedModel):
    """In-app notification delivered to a user for workspace, project, or task events."""

    class EventType(models.TextChoices):
        TASK_ASSIGNED = "task_assigned", "Task Assigned"
        TASK_UPDATED = "task_updated", "Task Updated"
        TASK_DEADLINE_APPROACHING = "task_deadline_approaching", "Task Deadline Approaching"
        TASK_OVERDUE = "task_overdue", "Task Overdue"
        NEW_COMMENT = "new_comment", "New Comment"
        USER_MENTIONED = "user_mentioned", "User Mentioned"
        WORKSPACE_INVITATION = "workspace_invitation", "Workspace Invitation"
        PROJECT_MEMBER_ADDED = "project_member_added", "Project Member Added"
        TASK_COMPLETED = "task_completed", "Task Completed"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="triggered_notifications",
    )
    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    event_type = models.CharField(max_length=40, choices=EventType.choices, db_index=True)
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.event_type} -> {self.recipient.email}"


class NotificationPreference(UUIDTimeStampedModel):
    """Per-user delivery preferences for in-app and email notifications."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preference",
    )
    in_app_enabled = models.BooleanField(default=True)
    email_enabled = models.BooleanField(default=True)
    email_task_assigned = models.BooleanField(default=True)
    email_mentions = models.BooleanField(default=True)
    email_comments = models.BooleanField(default=False)
    email_deadlines = models.BooleanField(default=True)

    def __str__(self) -> str:
        return f"NotificationPreference({self.user.email})"
