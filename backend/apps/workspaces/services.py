import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.audit.services import log_audit_event

from .models import Workspace, WorkspaceInvitation, WorkspaceMember
from .tasks import send_workspace_invitation_email_task

INVITATION_TTL_DAYS = 7
ALLOWED_WORKSPACE_SETTINGS_KEYS = {
    "default_task_status",
    "allow_guest_comments",
    "allow_admins_create_admins",
    "member_can_create_tasks",
    "timezone",
}


def _generate_unique_slug(name: str) -> str:
    base = slugify(name)[:120] or "workspace"
    slug = base
    while Workspace.objects.filter(slug=slug).exists():
        slug = f"{base}-{secrets.token_hex(3)}"
    return slug


def _require_not_archived(workspace: Workspace) -> None:
    if workspace.is_archived:
        raise ValidationError({"detail": "This workspace is archived and cannot be modified."})


def _sanitize_settings(raw_settings: dict) -> dict:
    if not isinstance(raw_settings, dict):
        raise ValidationError({"settings": ["Settings must be a JSON object."]})
    unknown = set(raw_settings.keys()) - ALLOWED_WORKSPACE_SETTINGS_KEYS
    if unknown:
        raise ValidationError(
            {"settings": [f"Unsupported setting keys: {', '.join(sorted(unknown))}."]}
        )
    return raw_settings


@transaction.atomic
def create_workspace(
    *,
    user,
    name: str,
    description: str = "",
    workspace_settings: dict | None = None,
    request=None,
) -> Workspace:
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValidationError({"name": ["Workspace name cannot be blank."]})

    sanitized_settings = _sanitize_settings(workspace_settings) if workspace_settings else {}
    workspace = Workspace.objects.create(
        name=cleaned_name,
        slug=_generate_unique_slug(cleaned_name),
        description=description.strip(),
        created_by=user,
        settings=sanitized_settings,
    )
    WorkspaceMember.objects.create(
        workspace=workspace,
        user=user,
        role=WorkspaceMember.Role.OWNER,
    )
    log_audit_event(
        action="workspace.created",
        actor=user,
        workspace_id=workspace.id,
        target_type="Workspace",
        target_id=str(workspace.id),
        metadata={"name": workspace.name},
        request=request,
    )
    return workspace


@transaction.atomic
def update_workspace(
    *,
    workspace: Workspace,
    actor_membership: WorkspaceMember,
    data: dict,
    request=None,
) -> Workspace:
    _require_not_archived(workspace)
    if actor_membership.role not in {WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN}:
        raise PermissionDenied("Only workspace owners and admins can update workspace settings.")

    updated_fields: list[str] = []
    if "name" in data:
        cleaned_name = data["name"].strip()
        if not cleaned_name:
            raise ValidationError({"name": ["Workspace name cannot be blank."]})
        workspace.name = cleaned_name
        updated_fields.append("name")

    if "description" in data:
        workspace.description = data["description"].strip()
        updated_fields.append("description")

    if "settings" in data:
        merged = {**workspace.settings, **_sanitize_settings(data["settings"])}
        workspace.settings = merged
        updated_fields.append("settings")

    if updated_fields:
        workspace.save(update_fields=[*updated_fields, "updated_at"])
        log_audit_event(
            action="workspace.updated",
            actor=actor_membership.user,
            workspace_id=workspace.id,
            target_type="Workspace",
            target_id=str(workspace.id),
            metadata={"updated_fields": updated_fields},
            request=request,
        )
    return workspace


@transaction.atomic
def set_workspace_archived(
    *,
    workspace: Workspace,
    actor_membership: WorkspaceMember,
    archived: bool,
    request=None,
) -> Workspace:
    if actor_membership.role not in {WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN}:
        raise PermissionDenied("Only workspace owners and admins can archive workspaces.")

    workspace.is_archived = archived
    workspace.archived_at = timezone.now() if archived else None
    workspace.save(update_fields=["is_archived", "archived_at", "updated_at"])

    log_audit_event(
        action="workspace.archived" if archived else "workspace.unarchived",
        actor=actor_membership.user,
        workspace_id=workspace.id,
        target_type="Workspace",
        target_id=str(workspace.id),
        request=request,
    )
    return workspace


@transaction.atomic
def delete_workspace(
    *,
    workspace: Workspace,
    actor_membership: WorkspaceMember,
    confirm_name: str,
    request=None,
) -> None:
    if actor_membership.role != WorkspaceMember.Role.OWNER:
        raise PermissionDenied("Only a workspace owner can delete a workspace.")

    if confirm_name.strip() != workspace.name:
        raise ValidationError(
            {"confirm_name": ["Confirmation name must exactly match the workspace name."]}
        )

    workspace_id = workspace.id
    workspace_name = workspace.name
    workspace.delete()

    log_audit_event(
        action="workspace.deleted",
        actor=actor_membership.user,
        workspace_id=workspace_id,
        target_type="Workspace",
        target_id=str(workspace_id),
        metadata={"name": workspace_name},
        request=request,
    )


@transaction.atomic
def invite_member(
    *,
    workspace: Workspace,
    actor_membership: WorkspaceMember,
    email: str,
    role: str,
    request=None,
) -> WorkspaceInvitation:
    _require_not_archived(workspace)
    if actor_membership.role not in {WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN}:
        raise PermissionDenied("Only workspace owners and admins can invite members.")

    if role == WorkspaceMember.Role.OWNER and actor_membership.role != WorkspaceMember.Role.OWNER:
        raise PermissionDenied("Only a workspace owner can invite another owner.")

    if (
        role == WorkspaceMember.Role.ADMIN
        and actor_membership.role == WorkspaceMember.Role.ADMIN
        and not workspace.settings.get("allow_admins_create_admins", False)
    ):
        raise PermissionDenied(
            "Workspace admins cannot invite other admins unless permitted by the owner."
        )

    normalized_email = email.strip().lower()

    if WorkspaceMember.objects.filter(
        workspace=workspace, user__email=normalized_email
    ).exists():
        raise ValidationError({"email": ["This user is already a member of the workspace."]})

    # Mark any expired pending invitations so a fresh invite can be sent cleanly
    WorkspaceInvitation.objects.filter(
        workspace=workspace,
        email=normalized_email,
        status=WorkspaceInvitation.Status.PENDING,
        expires_at__lte=timezone.now(),
    ).update(status=WorkspaceInvitation.Status.EXPIRED)

    if WorkspaceInvitation.objects.filter(
        workspace=workspace,
        email=normalized_email,
        status=WorkspaceInvitation.Status.PENDING,
    ).exists():
        raise ValidationError({"email": ["A pending invitation already exists for this email."]})

    raw_token = WorkspaceInvitation.generate_raw_token()
    invitation = WorkspaceInvitation.objects.create(
        workspace=workspace,
        email=normalized_email,
        role=role,
        invited_by=actor_membership.user,
        token_hash=WorkspaceInvitation.hash_raw_token(raw_token),
        expires_at=timezone.now() + timedelta(days=INVITATION_TTL_DAYS),
    )

    accept_url = f"{settings.FRONTEND_URL}/invitations/accept?{urlencode({'token': raw_token})}"
    inviter_name = actor_membership.user.full_name or actor_membership.user.email
    transaction.on_commit(
        lambda: send_workspace_invitation_email_task.delay(
            email=normalized_email,
            workspace_name=workspace.name,
            role=role,
            inviter_name=inviter_name,
            accept_url=accept_url,
        )
    )

    log_audit_event(
        action="workspace.member_invited",
        actor=actor_membership.user,
        workspace_id=workspace.id,
        target_type="WorkspaceInvitation",
        target_id=str(invitation.id),
        metadata={"email": normalized_email, "role": role},
        request=request,
    )
    return invitation


@transaction.atomic
def revoke_invitation(
    *,
    workspace: Workspace,
    invitation: WorkspaceInvitation,
    actor_membership: WorkspaceMember,
    request=None,
) -> WorkspaceInvitation:
    if actor_membership.role not in {WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN}:
        raise PermissionDenied("Only workspace owners and admins can revoke invitations.")

    if invitation.workspace_id != workspace.id:
        raise ValidationError({"detail": "Invitation does not belong to this workspace."})

    if invitation.status != WorkspaceInvitation.Status.PENDING:
        raise ValidationError({"detail": "Only pending invitations can be revoked."})

    invitation.status = WorkspaceInvitation.Status.REVOKED
    invitation.responded_at = timezone.now()
    invitation.save(update_fields=["status", "responded_at", "updated_at"])

    log_audit_event(
        action="workspace.invitation_revoked",
        actor=actor_membership.user,
        workspace_id=workspace.id,
        target_type="WorkspaceInvitation",
        target_id=str(invitation.id),
        metadata={"email": invitation.email},
        request=request,
    )
    return invitation


def _resolve_pending_invitation_for_user(
    *,
    user,
    raw_token: str | None = None,
    invitation_id=None,
) -> WorkspaceInvitation:
    if raw_token:
        invitation = (
            WorkspaceInvitation.objects.select_related("workspace")
            .filter(
                token_hash=WorkspaceInvitation.hash_raw_token(raw_token),
                status=WorkspaceInvitation.Status.PENDING,
            )
            .first()
        )
    elif invitation_id:
        invitation = (
            WorkspaceInvitation.objects.select_related("workspace")
            .filter(
                id=invitation_id,
                email=user.email.lower(),
                status=WorkspaceInvitation.Status.PENDING,
            )
            .first()
        )
    else:
        raise ValidationError({"detail": "Either token or invitation_id is required."})

    if invitation is None:
        raise ValidationError({"detail": "Invitation is invalid or no longer pending."})

    if invitation.is_expired:
        invitation.status = WorkspaceInvitation.Status.EXPIRED
        invitation.save(update_fields=["status", "updated_at"])
        raise ValidationError({"detail": "This invitation has expired."})

    if invitation.email.lower() != user.email.lower():
        raise PermissionDenied("This invitation was sent to a different email address.")

    _require_not_archived(invitation.workspace)
    return invitation


@transaction.atomic
def accept_invitation(
    *,
    user,
    raw_token: str | None = None,
    invitation_id=None,
    request=None,
) -> WorkspaceMember:
    invitation = _resolve_pending_invitation_for_user(
        user=user,
        raw_token=raw_token,
        invitation_id=invitation_id,
    )

    membership, created = WorkspaceMember.objects.get_or_create(
        workspace=invitation.workspace,
        user=user,
        defaults={
            "role": invitation.role,
            "invited_by": invitation.invited_by,
        },
    )
    if not created:
        raise ValidationError({"detail": "You are already a member of this workspace."})

    invitation.status = WorkspaceInvitation.Status.ACCEPTED
    invitation.responded_at = timezone.now()
    invitation.save(update_fields=["status", "responded_at", "updated_at"])

    log_audit_event(
        action="workspace.invitation_accepted",
        actor=user,
        workspace_id=invitation.workspace_id,
        target_type="WorkspaceMember",
        target_id=str(membership.id),
        metadata={"role": membership.role},
        request=request,
    )
    return membership


@transaction.atomic
def reject_invitation(
    *,
    user,
    raw_token: str | None = None,
    invitation_id=None,
    request=None,
) -> WorkspaceInvitation:
    invitation = _resolve_pending_invitation_for_user(
        user=user,
        raw_token=raw_token,
        invitation_id=invitation_id,
    )

    invitation.status = WorkspaceInvitation.Status.REJECTED
    invitation.responded_at = timezone.now()
    invitation.save(update_fields=["status", "responded_at", "updated_at"])

    log_audit_event(
        action="workspace.invitation_rejected",
        actor=user,
        workspace_id=invitation.workspace_id,
        target_type="WorkspaceInvitation",
        target_id=str(invitation.id),
        request=request,
    )
    return invitation


@transaction.atomic
def update_member_role(
    *,
    workspace: Workspace,
    target_membership: WorkspaceMember,
    actor_membership: WorkspaceMember,
    new_role: str,
    request=None,
) -> WorkspaceMember:
    _require_not_archived(workspace)
    if actor_membership.role not in {WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN}:
        raise PermissionDenied("Only workspace owners and admins can change member roles.")

    if target_membership.workspace_id != workspace.id:
        raise ValidationError({"detail": "Member does not belong to this workspace."})

    is_actor_owner = actor_membership.role == WorkspaceMember.Role.OWNER
    if not is_actor_owner and (
        target_membership.role == WorkspaceMember.Role.OWNER
        or new_role == WorkspaceMember.Role.OWNER
    ):
        raise PermissionDenied("Only a workspace owner can assign or modify the Owner role.")

    if (
        not is_actor_owner
        and new_role == WorkspaceMember.Role.ADMIN
        and not workspace.settings.get("allow_admins_create_admins", False)
    ):
        raise PermissionDenied(
            "Workspace admins cannot promote members to Admin unless permitted by the owner."
        )

    if (
        target_membership.role == WorkspaceMember.Role.OWNER
        and new_role != WorkspaceMember.Role.OWNER
    ):
        owner_count = WorkspaceMember.objects.filter(
            workspace=workspace, role=WorkspaceMember.Role.OWNER
        ).count()
        if owner_count <= 1:
            raise ValidationError(
                {"role": ["Workspace must retain at least one owner."]}
            )

    old_role = target_membership.role
    target_membership.role = new_role
    target_membership.save(update_fields=["role", "updated_at"])

    log_audit_event(
        action="workspace.member_role_updated",
        actor=actor_membership.user,
        workspace_id=workspace.id,
        target_type="WorkspaceMember",
        target_id=str(target_membership.id),
        metadata={
            "target_user_id": str(target_membership.user_id),
            "old_role": old_role,
            "new_role": new_role,
        },
        request=request,
    )
    return target_membership


@transaction.atomic
def remove_member(
    *,
    workspace: Workspace,
    target_membership: WorkspaceMember,
    actor_membership: WorkspaceMember,
    request=None,
) -> None:
    _require_not_archived(workspace)
    if target_membership.workspace_id != workspace.id:
        raise ValidationError({"detail": "Member does not belong to this workspace."})

    is_self = target_membership.user_id == actor_membership.user_id
    if not is_self:
        if actor_membership.role not in {WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN}:
            raise PermissionDenied("You do not have permission to remove members.")
        if (
            target_membership.role == WorkspaceMember.Role.OWNER
            and actor_membership.role != WorkspaceMember.Role.OWNER
        ):
            raise PermissionDenied("Only a workspace owner can remove another owner.")

    if target_membership.role == WorkspaceMember.Role.OWNER:
        owner_count = WorkspaceMember.objects.filter(
            workspace=workspace, role=WorkspaceMember.Role.OWNER
        ).count()
        if owner_count <= 1:
            raise ValidationError(
                {"detail": "Cannot remove the sole remaining owner of the workspace."}
            )

    removed_user_id = str(target_membership.user_id)
    removed_email = target_membership.user.email
    target_membership.delete()

    log_audit_event(
        action="workspace.member_left" if is_self else "workspace.member_removed",
        actor=actor_membership.user,
        workspace_id=workspace.id,
        target_type="User",
        target_id=removed_user_id,
        metadata={"email": removed_email},
        request=request,
    )


@transaction.atomic
def transfer_ownership(
    *,
    workspace: Workspace,
    actor_membership: WorkspaceMember,
    target_membership: WorkspaceMember,
    confirm_name: str,
    request=None,
) -> WorkspaceMember:
    _require_not_archived(workspace)
    if actor_membership.role != WorkspaceMember.Role.OWNER:
        raise PermissionDenied("Only the workspace owner can transfer ownership.")

    if confirm_name.strip() != workspace.name:
        raise ValidationError(
            {"confirm_name": ["Confirmation name must exactly match the workspace name."]}
        )

    if target_membership.workspace_id != workspace.id:
        raise ValidationError({"member_id": ["Target member does not belong to this workspace."]})

    if target_membership.user_id == actor_membership.user_id:
        raise ValidationError({"member_id": ["You are already the owner of this workspace."]})

    target_membership.role = WorkspaceMember.Role.OWNER
    target_membership.save(update_fields=["role", "updated_at"])

    actor_membership.role = WorkspaceMember.Role.ADMIN
    actor_membership.save(update_fields=["role", "updated_at"])

    log_audit_event(
        action="workspace.ownership_transferred",
        actor=actor_membership.user,
        workspace_id=workspace.id,
        target_type="Workspace",
        target_id=str(workspace.id),
        metadata={
            "previous_owner_email": actor_membership.user.email,
            "new_owner_email": target_membership.user.email,
        },
        request=request,
    )
    return target_membership


@transaction.atomic
def update_workspace_logo(
    *,
    workspace: Workspace,
    actor_membership: WorkspaceMember,
    image_file,
    request=None,
) -> Workspace:
    _require_not_archived(workspace)
    if actor_membership.role not in {WorkspaceMember.Role.OWNER, WorkspaceMember.Role.ADMIN}:
        raise PermissionDenied("Only workspace owners and admins can update the workspace logo.")

    if image_file.size > settings.MAX_AVATAR_UPLOAD_SIZE_BYTES:
        raise ValidationError({"logo": ["Logo image must be 2 MB or smaller."]})

    try:
        image_file.seek(0)
        with Image.open(image_file) as img:
            img.verify()
            if img.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValidationError({"logo": ["Only JPEG, PNG, and WebP images are allowed."]})
        image_file.seek(0)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError({"logo": ["Uploaded file is not a valid image."]}) from exc

    if workspace.logo:
        workspace.logo.delete(save=False)

    workspace.logo = image_file
    workspace.save(update_fields=["logo", "updated_at"])
    log_audit_event(
        action="workspace.logo_updated",
        actor=actor_membership.user,
        workspace_id=workspace.id,
        target_type="Workspace",
        target_id=str(workspace.id),
        request=request,
    )
    return workspace
