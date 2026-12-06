from django.db import transaction
from django.utils import timezone

from apps.collaboration.realtime import broadcast_to_group, user_notifications_group_name

from .models import Notification, NotificationPreference
from .selectors import get_or_create_preferences
from .tasks import send_notification_email_task


def _should_send_email(prefs: NotificationPreference, event_type: str) -> bool:
    if not prefs.email_enabled:
        return False
    mapping = {
        Notification.EventType.TASK_ASSIGNED: prefs.email_task_assigned,
        Notification.EventType.USER_MENTIONED: prefs.email_mentions,
        Notification.EventType.NEW_COMMENT: prefs.email_comments,
        Notification.EventType.TASK_DEADLINE_APPROACHING: prefs.email_deadlines,
        Notification.EventType.TASK_OVERDUE: prefs.email_deadlines,
    }
    return mapping.get(event_type, True)


def notify_user(
    *,
    recipient,
    event_type: str,
    title: str,
    message: str = "",
    actor=None,
    workspace=None,
    target_type: str = "",
    target_id: str = "",
) -> Notification | None:
    """Create in-app notification, push real-time WebSocket event, and queue async email."""
    if actor is not None and actor.id == recipient.id:
        return None

    prefs = get_or_create_preferences(recipient)
    notification = None

    if prefs.in_app_enabled:
        notification = Notification.objects.create(
            recipient=recipient,
            actor=actor,
            workspace=workspace,
            event_type=event_type,
            title=title[:200],
            message=message,
            target_type=target_type,
            target_id=str(target_id) if target_id else "",
        )
        broadcast_to_group(
            user_notifications_group_name(recipient.id),
            "notification.created",
            {
                "id": str(notification.id),
                "event_type": notification.event_type,
                "title": notification.title,
                "target_type": notification.target_type,
                "target_id": notification.target_id,
            },
        )

    if _should_send_email(prefs, event_type):
        body = message or title
        transaction.on_commit(
            lambda: send_notification_email_task.delay(
                email=recipient.email,
                subject=title[:120],
                message=body,
            )
        )

    return notification


def mark_notification_read(*, notification: Notification) -> Notification:
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at", "updated_at"])
    return notification


def mark_all_read(*, user) -> int:
    return Notification.objects.filter(recipient=user, is_read=False).update(
        is_read=True,
        read_at=timezone.now(),
    )


def update_preferences(*, user, data: dict) -> NotificationPreference:
    prefs = get_or_create_preferences(user)
    updated = []
    for field in (
        "in_app_enabled",
        "email_enabled",
        "email_task_assigned",
        "email_mentions",
        "email_comments",
        "email_deadlines",
    ):
        if field in data:
            setattr(prefs, field, data[field])
            updated.append(field)
    if updated:
        prefs.save(update_fields=[*updated, "updated_at"])
    return prefs
