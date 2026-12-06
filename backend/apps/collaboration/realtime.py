from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings


def broadcast_to_group(group_name: str, event_type: str, payload: dict) -> None:
    """Safely send an event to a Django Channels group (no-op if disabled/unavailable)."""
    if not getattr(settings, "REALTIME_BROADCAST_ENABLED", True):
        return
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    try:
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "realtime_event",
                "event": event_type,
                "payload": payload,
            },
        )
    except Exception:
        # Never break core HTTP mutations if Redis/WebSocket layer is temporarily down
        pass


def project_group_name(project_id) -> str:
    return f"project_{project_id}"


def user_notifications_group_name(user_id) -> str:
    return f"user_notifications_{user_id}"
