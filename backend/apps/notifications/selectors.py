from django.db.models import QuerySet

from .models import Notification, NotificationPreference


def get_or_create_preferences(user) -> NotificationPreference:
    prefs, _ = NotificationPreference.objects.get_or_create(user=user)
    return prefs


def list_user_notifications(*, user, is_read: bool | None = None) -> QuerySet[Notification]:
    qs = Notification.objects.filter(recipient=user).select_related("actor", "workspace")
    if is_read is not None:
        qs = qs.filter(is_read=is_read)
    return qs


def count_unread_notifications(*, user) -> int:
    return Notification.objects.filter(recipient=user, is_read=False).count()
