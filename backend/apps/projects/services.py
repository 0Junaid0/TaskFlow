import re
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.audit.services import log_audit_event
from apps.workspaces.models import Workspace, WorkspaceMember
from apps.workspaces.permissions import ADMIN_ROLES, MANAGER_ROLES

from .models import Project, ProjectInvitation, ProjectMember
from .permissions import (
    user_can_edit_project_details,
    user_can_manage_project,
    user_can_remove_protected_project_member,
)

PROJECT_INVITATION_TTL_DAYS = 7


def _generate_unique_project_key(workspace: Workspace, name: str, requested_key: str = "") -> str:
    if requested_key.strip():
        candidate = re.sub(r"[^A-Z0-9]", "", requested_key.strip().upper())[:12]
        if len(candidate) < 2:
            raise ValidationError({"key": ["Project key must be at least 2 alphanumeric chars."]})
        if Project.objects.filter(workspace=workspace, key=candidate).exists():
            raise ValidationError({"key": ["A project with this key already exists in workspace."]})
        return candidate

    letters = re.sub(r"[^A-Z0-9]", "", name.upper())
    base = (letters[:4] or "PRJ").ljust(2, "X")
    candidate = base
    while Project.objects.filter(workspace=workspace, key=candidate).exists():
        candidate = f"{base[:6]}{secrets.token_hex(2).upper()}"[:12]
    return candidate


def _require_workspace_active(workspace: Workspace | None) -> None:
    if workspace is None:
        return
    if workspace.is_archived:
        raise ValidationError({"detail": "Cannot modify projects in an archived workspace."})
    if workspace.is_suspended:
        raise PermissionDenied("This workspace has been suspended.")


def _require_project_not_archived(project: Project) -> None:
    if project.status == Project.Status.ARCHIVED:
        raise ValidationError({"detail": "This project is archived. Restore it before editing."})


def _validate_dates(start_date, deadline) -> None:
    if start_date and deadline and deadline < start_date:
        raise ValidationError({"deadline": ["Deadline cannot be earlier than the start date."]})


def _resolve_workspace_user(workspace: Workspace, user_id) -> User:
    membership = (
        WorkspaceMember.objects.select_related("user")
        .filter(workspace=workspace, user_id=user_id)
        .first()
    )
    if membership is None:
        raise ValidationError({"user_id": ["User must be an active member of this workspace."]})
    return membership.user


@transaction.atomic
def create_project(
    *,
    workspace: Workspace,
    actor_membership: WorkspaceMember,
    name: str,
    key: str = "",
    description: str = "",
    status: str = Project.Status.PLANNING,
    priority: str = Project.Priority.MEDIUM,
    is_private: bool = False,
    settings: dict | None = None,
    manager_id=None,
    start_date=None,
    deadline=None,
    request=None,
) -> Project:
    _require_workspace_active(workspace)
    if actor_membership.role not in MANAGER_ROLES:
        raise PermissionDenied("Only owners, admins, and project managers can create projects.")

    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValidationError({"name": ["Project name cannot be blank."]})

    _validate_dates(start_date, deadline)
    project_key = _generate_unique_project_key(workspace, cleaned_name, key)

    manager = actor_membership.user
    if manager_id is not None:
        manager = _resolve_workspace_user(workspace, manager_id)

    project = Project.objects.create(
        workspace=workspace,
        is_personal=False,
        is_private=is_private,
        name=cleaned_name,
        key=project_key,
        description=description.strip(),
        status=status,
        priority=priority,
        settings=settings or {},
        manager=manager,
        created_by=actor_membership.user,
        start_date=start_date,
        deadline=deadline,
        archived_at=timezone.now() if status == Project.Status.ARCHIVED else None,
    )

    # Ensure creator and manager are project members
    ProjectMember.objects.get_or_create(
        project=project,
        user=manager,
        defaults={"role": ProjectMember.Role.MANAGER, "added_by": actor_membership.user},
    )
    if actor_membership.user_id != manager.id:
        ProjectMember.objects.get_or_create(
            project=project,
            user=actor_membership.user,
            defaults={"role": ProjectMember.Role.MANAGER, "added_by": actor_membership.user},
        )

    log_audit_event(
        action="project.created",
        actor=actor_membership.user,
        workspace_id=workspace.id,
        target_type="Project",
        target_id=str(project.id),
        metadata={"name": project.name, "key": project.key},
        request=request,
    )
    return project


@transaction.atomic
def create_personal_project(
    *,
    user: User,
    name: str,
    key: str = "",
    description: str = "",
    status: str = Project.Status.PLANNING,
    priority: str = Project.Priority.MEDIUM,
    start_date=None,
    deadline=None,
    request=None,
) -> Project:
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValidationError({"name": ["Project name cannot be blank."]})
    _validate_dates(start_date, deadline)

    if key.strip():
        project_key = re.sub(r"[^A-Z0-9]", "", key.strip().upper())[:12]
        if len(project_key) < 2:
            raise ValidationError({"key": ["Project key must be at least 2 alphanumeric chars."]})
        if Project.objects.filter(is_personal=True, personal_owner=user, key=project_key).exists():
            raise ValidationError({"key": ["You already have a personal project with this key."]})
    else:
        letters = re.sub(r"[^A-Z0-9]", "", cleaned_name.upper())
        base = (letters[:4] or "PER").ljust(2, "X")
        project_key = base
        while Project.objects.filter(
            is_personal=True, personal_owner=user, key=project_key
        ).exists():
            project_key = f"{base[:6]}{secrets.token_hex(2).upper()}"[:12]

    project = Project.objects.create(
        workspace=None,
        is_personal=True,
        personal_owner=user,
        is_private=True,
        name=cleaned_name,
        key=project_key,
        description=description.strip(),
        status=status,
        priority=priority,
        manager=user,
        created_by=user,
        start_date=start_date,
        deadline=deadline,
    )
    log_audit_event(
        action="project.personal_created",
        actor=user,
        target_type="Project",
        target_id=str(project.id),
        metadata={"name": project.name, "key": project.key},
        request=request,
    )
    return project


@transaction.atomic
def update_project(
    *,
    project: Project,
    actor_membership: WorkspaceMember | None,
    data: dict,
    actor_user=None,
    request=None,
) -> Project:
    _require_workspace_active(project.workspace)
    _require_project_not_archived(project)
    user = actor_user or (actor_membership.user if actor_membership else None)
    if not user_can_edit_project_details(project, user):
        is_progress_only = bool(data) and set(data.keys()) == {"progress"}
        if not (is_progress_only and user_can_manage_project(project, actor_membership, user=user)):
            raise PermissionDenied(
                "Only the creator of this project can change project details. "
                "Project managers may update progress."
            )

    new_start = data.get("start_date", project.start_date)
    new_deadline = data.get("deadline", project.deadline)
    _validate_dates(new_start, new_deadline)

    updated_fields: list[str] = []
    if "name" in data:
        cleaned_name = data["name"].strip()
        if not cleaned_name:
            raise ValidationError({"name": ["Project name cannot be blank."]})
        project.name = cleaned_name
        updated_fields.append("name")

    if "description" in data:
        project.description = data["description"].strip()
        updated_fields.append("description")

    for field in ("status", "priority", "start_date", "deadline", "progress", "is_private"):
        if field in data:
            setattr(project, field, data[field])
            updated_fields.append(field)

    if "settings" in data and isinstance(data["settings"], dict):
        project.settings = {**project.settings, **data["settings"]}
        updated_fields.append("settings")

    if "status" in data and data["status"] == Project.Status.ARCHIVED:
        project.archived_at = timezone.now()
        updated_fields.append("archived_at")

    if "manager_id" in data:
        if data["manager_id"] is None:
            project.manager = None
        else:
            new_manager = _resolve_workspace_user(project.workspace, data["manager_id"])
            project.manager = new_manager
            ProjectMember.objects.update_or_create(
                project=project,
                user=new_manager,
                defaults={"role": ProjectMember.Role.MANAGER, "added_by": actor_membership.user},
            )
        updated_fields.append("manager")

    if updated_fields:
        project.save(update_fields=[*updated_fields, "updated_at"])
        log_audit_event(
            action="project.updated",
            actor=user,
            workspace_id=project.workspace_id,
            target_type="Project",
            target_id=str(project.id),
            metadata={"updated_fields": updated_fields},
            request=request,
        )
    return project


@transaction.atomic
def set_project_archived(
    *,
    project: Project,
    actor_membership: WorkspaceMember,
    archived: bool,
    request=None,
) -> Project:
    _require_workspace_active(project.workspace)
    if not user_can_manage_project(project, actor_membership):
        raise PermissionDenied("You do not have permission to archive this project.")

    if archived:
        project.status = Project.Status.ARCHIVED
        project.archived_at = timezone.now()
    else:
        project.status = Project.Status.ACTIVE
        project.archived_at = None

    project.save(update_fields=["status", "archived_at", "updated_at"])
    log_audit_event(
        action="project.archived" if archived else "project.unarchived",
        actor=actor_membership.user,
        workspace_id=project.workspace_id,
        target_type="Project",
        target_id=str(project.id),
        request=request,
    )
    return project


@transaction.atomic
def delete_project(
    *,
    project: Project,
    actor_membership: WorkspaceMember | None,
    confirm_name: str,
    actor_user=None,
    request=None,
) -> None:
    user = actor_user or (actor_membership.user if actor_membership else None)
    if project.is_personal:
        if user is None or project.personal_owner_id != user.id:
            raise PermissionDenied("Only the personal project owner can delete it.")
    elif actor_membership is None or actor_membership.role not in ADMIN_ROLES:
        raise PermissionDenied("Only workspace owners and admins can delete projects.")

    if confirm_name.strip() != project.name:
        raise ValidationError(
            {"confirm_name": ["Confirmation name must exactly match the project name."]}
        )

    project_id = str(project.id)
    workspace_id = project.workspace_id
    project_name = project.name
    project.delete()

    log_audit_event(
        action="project.deleted",
        actor=user,
        workspace_id=workspace_id,
        target_type="Project",
        target_id=project_id,
        metadata={"name": project_name},
        request=request,
    )


@transaction.atomic
def invite_to_project(
    *,
    project: Project,
    actor_membership: WorkspaceMember,
    email: str,
    role: str = ProjectMember.Role.GUEST,
    can_comment: bool = True,
    can_upload_attachments: bool = False,
    request=None,
) -> tuple[ProjectInvitation, str]:
    if project.is_personal:
        raise ValidationError({"detail": "Personal projects cannot have team invitations."})
    _require_workspace_active(project.workspace)
    _require_project_not_archived(project)
    if not user_can_manage_project(project, actor_membership):
        raise PermissionDenied("You do not have permission to invite users to this project.")

    normalized_email = email.strip().lower()
    if ProjectMember.objects.filter(project=project, user__email=normalized_email).exists():
        raise ValidationError({"email": ["This user is already a member of this project."]})

    ProjectInvitation.objects.filter(
        project=project,
        email=normalized_email,
        status=ProjectInvitation.Status.PENDING,
        expires_at__lte=timezone.now(),
    ).update(status=ProjectInvitation.Status.EXPIRED)

    if ProjectInvitation.objects.filter(
        project=project,
        email=normalized_email,
        status=ProjectInvitation.Status.PENDING,
    ).exists():
        raise ValidationError({"email": ["A pending project invitation already exists."]})

    raw_token = ProjectInvitation.generate_raw_token()
    inv = ProjectInvitation.objects.create(
        project=project,
        email=normalized_email,
        role=role,
        can_comment=can_comment,
        can_upload_attachments=can_upload_attachments,
        invited_by=actor_membership.user,
        token_hash=ProjectInvitation.hash_raw_token(raw_token),
        expires_at=timezone.now() + timedelta(days=PROJECT_INVITATION_TTL_DAYS),
    )
    log_audit_event(
        action="project.invitation_created",
        actor=actor_membership.user,
        workspace_id=project.workspace_id,
        target_type="Project",
        target_id=str(project.id),
        metadata={"email": normalized_email, "role": role},
        request=request,
    )
    return inv, raw_token


@transaction.atomic
def accept_project_invitation(*, user: User, raw_token: str, request=None) -> ProjectMember:
    inv = (
        ProjectInvitation.objects.select_related("project", "project__workspace")
        .filter(
            token_hash=ProjectInvitation.hash_raw_token(raw_token),
            status=ProjectInvitation.Status.PENDING,
        )
        .first()
    )
    if inv is None:
        raise ValidationError({"token": ["Project invitation is invalid or no longer pending."]})
    if inv.is_expired:
        inv.status = ProjectInvitation.Status.EXPIRED
        inv.save(update_fields=["status", "updated_at"])
        raise ValidationError({"token": ["This project invitation has expired."]})
    if inv.email.lower() != user.email.lower():
        raise PermissionDenied("This invitation was sent to a different email address.")

    _require_workspace_active(inv.project.workspace)
    _require_project_not_archived(inv.project)

    # Ensure external guest gets a project-scoped GUEST workspace membership if not yet in workspace
    WorkspaceMember.objects.get_or_create(
        workspace=inv.project.workspace,
        user=user,
        defaults={"role": WorkspaceMember.Role.GUEST, "invited_by": inv.invited_by},
    )

    member, created = ProjectMember.objects.get_or_create(
        project=inv.project,
        user=user,
        defaults={
            "role": inv.role,
            "can_comment": inv.can_comment,
            "can_upload_attachments": inv.can_upload_attachments,
            "added_by": inv.invited_by,
        },
    )
    if not created:
        raise ValidationError({"detail": "You are already a member of this project."})

    inv.status = ProjectInvitation.Status.ACCEPTED
    inv.responded_at = timezone.now()
    inv.save(update_fields=["status", "responded_at", "updated_at"])

    log_audit_event(
        action="project.invitation_accepted",
        actor=user,
        workspace_id=inv.project.workspace_id,
        target_type="Project",
        target_id=str(inv.project_id),
        metadata={"role": member.role},
        request=request,
    )
    return member


@transaction.atomic
def reject_project_invitation(*, user: User, raw_token: str) -> ProjectInvitation:
    inv = (
        ProjectInvitation.objects.filter(
            token_hash=ProjectInvitation.hash_raw_token(raw_token),
            status=ProjectInvitation.Status.PENDING,
        )
        .first()
    )
    if inv is None:
        raise ValidationError({"token": ["Project invitation is invalid or no longer pending."]})
    if inv.email.lower() != user.email.lower():
        raise PermissionDenied("This invitation was sent to a different email address.")
    inv.status = ProjectInvitation.Status.REJECTED
    inv.responded_at = timezone.now()
    inv.save(update_fields=["status", "responded_at", "updated_at"])
    return inv


@transaction.atomic
def add_project_member(
    *,
    project: Project,
    actor_membership: WorkspaceMember,
    user_id,
    role: str = ProjectMember.Role.CONTRIBUTOR,
    request=None,
) -> ProjectMember:
    _require_workspace_active(project.workspace)
    _require_project_not_archived(project)
    if not user_can_manage_project(project, actor_membership):
        raise PermissionDenied("You do not have permission to add project members.")

    target_user = _resolve_workspace_user(project.workspace, user_id)
    if ProjectMember.objects.filter(project=project, user=target_user).exists():
        raise ValidationError({"user_id": ["User is already a member of this project."]})

    member = ProjectMember.objects.create(
        project=project,
        user=target_user,
        role=role,
        added_by=actor_membership.user,
    )
    log_audit_event(
        action="project.member_added",
        actor=actor_membership.user,
        workspace_id=project.workspace_id,
        target_type="Project",
        target_id=str(project.id),
        metadata={"user_email": target_user.email, "role": role},
        request=request,
    )
    return member


@transaction.atomic
def update_project_member_role(
    *,
    project: Project,
    target_member: ProjectMember,
    actor_membership: WorkspaceMember,
    new_role: str,
    actor_user=None,
    request=None,
) -> ProjectMember:
    _require_workspace_active(project.workspace)
    _require_project_not_archived(project)
    if target_member.project_id != project.id:
        raise ValidationError({"detail": "Member does not belong to this project."})

    user = actor_user or actor_membership.user
    if not user_can_manage_project(project, actor_membership, user=user):
        raise PermissionDenied("You do not have permission to update project member roles.")

    target_ws_role = (
        WorkspaceMember.objects.filter(
            workspace_id=project.workspace_id,
            user_id=target_member.user_id,
        )
        .values_list("role", flat=True)
        .first()
    )
    is_protected_target = (
        target_member.user_id == project.created_by_id or target_ws_role in ADMIN_ROLES
    )
    if is_protected_target and not user_can_remove_protected_project_member(
        actor_membership, user=user
    ):
        raise PermissionDenied(
            "Only the workspace owner or a platform administrator can change "
            "the role of an owner, workspace admin, or the project creator."
        )

    old_role = target_member.role
    target_member.role = new_role
    target_member.save(update_fields=["role", "updated_at"])

    log_audit_event(
        action="project.member_role_updated",
        actor=user,
        workspace_id=project.workspace_id,
        target_type="Project",
        target_id=str(project.id),
        metadata={
            "user_email": target_member.user.email,
            "old_role": old_role,
            "new_role": new_role,
        },
        request=request,
    )
    return target_member


@transaction.atomic
def remove_project_member(
    *,
    project: Project,
    target_member: ProjectMember,
    actor_membership: WorkspaceMember,
    actor_user=None,
    request=None,
) -> None:
    _require_workspace_active(project.workspace)
    _require_project_not_archived(project)
    if target_member.project_id != project.id:
        raise ValidationError({"detail": "Member does not belong to this project."})

    user = actor_user or actor_membership.user
    is_self_removal = target_member.user_id == user.id
    if not is_self_removal and not user_can_manage_project(project, actor_membership, user=user):
        raise PermissionDenied("You do not have permission to remove project members.")

    # Protected members: Workspace Owner, Workspace Admin, or the project creator.
    # Only the Workspace Owner or a Platform Administrator can remove them (unless self-leaving).
    target_ws_role = (
        WorkspaceMember.objects.filter(
            workspace_id=project.workspace_id,
            user_id=target_member.user_id,
        )
        .values_list("role", flat=True)
        .first()
    )
    is_protected_target = (
        target_member.user_id == project.created_by_id
        or target_ws_role in ADMIN_ROLES
    )
    if (
        not is_self_removal
        and is_protected_target
        and not user_can_remove_protected_project_member(actor_membership, user=user)
    ):
        raise PermissionDenied(
            "Only the workspace owner or a platform administrator can remove "
            "an owner, workspace admin, or the project creator."
        )

    removed_email = target_member.user.email
    removed_user_id = target_member.user_id
    if project.manager_id == removed_user_id:
        project.manager = None
        project.save(update_fields=["manager", "updated_at"])

    # Unassign this user from all tasks in the project upon removal or self-leave.
    from apps.tasks.models import TaskAssignee

    removed_assignments, _ = TaskAssignee.objects.filter(
        task__project=project,
        user_id=removed_user_id,
    ).delete()

    target_member.delete()
    log_audit_event(
        action="project.member_left" if is_self_removal else "project.member_removed",
        actor=user,
        workspace_id=project.workspace_id,
        target_type="Project",
        target_id=str(project.id),
        metadata={
            "user_email": removed_email,
            "self_removed": is_self_removal,
            "removed_task_assignments": removed_assignments,
        },
        request=request,
    )
