from typing import Any
from uuid import UUID

from .models import AuditLog


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit_event(
    *,
    action: str,
    actor=None,
    workspace_id: UUID | None = None,
    target_type: str = "",
    target_id: str = "",
    metadata: dict[str, Any] | None = None,
    request=None,
) -> AuditLog:
    """Record a security/activity audit event without storing secrets."""
    user_agent = ""
    if request is not None:
        user_agent = (request.META.get("HTTP_USER_AGENT") or "")[:512]

    return AuditLog.objects.create(
        actor=actor if (actor and getattr(actor, "is_authenticated", True)) else None,
        workspace_id=workspace_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id else "",
        ip_address=get_client_ip(request),
        user_agent=user_agent,
        metadata=metadata or {},
    )
