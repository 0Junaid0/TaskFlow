import re
import secrets

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.audit.services import log_audit_event
from apps.workspaces.models import Workspace, WorkspaceMember
from apps.workspaces.permissions import ADMIN_ROLES, MANAGER_ROLES

from .models import Project, ProjectMember
from .permissions import user_can_manage_project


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


def _require_workspace_active(workspace: Workspace) -> None:
    if workspace.is_archived:
        raise ValidationError({"detail": "Cannot modify projects in an archived workspace."})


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
        name=cleaned_name,
        key=project_key,
        description=description.strip(),
        status=status,
        priority=priority,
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
def update_project(
    *,
    project: Project,
    actor_membership: WorkspaceMember,
    data: dict,
    request=None,
) -> Project:
    _require_workspace_active(project.workspace)
    _require_project_not_archived(project)
    if not user_can_manage_project(project, actor_membership):
        raise PermissionDenied("You do not have permission to update this project.")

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

    for field in ("status", "priority", "start_date", "deadline", "progress"):
        if field in data:
            setattr(project, field, data[field])
            updated_fields.append(field)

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
            actor=actor_membership.user,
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
    actor_membership: WorkspaceMember,
    confirm_name: str,
    request=None,
) -> None:
    if actor_membership.role not in ADMIN_ROLES:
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
        actor=actor_membership.user,
        workspace_id=workspace_id,
        target_type="Project",
        target_id=project_id,
        metadata={"name": project_name},
        request=request,
    )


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
def remove_project_member(
    *,
    project: Project,
    target_member: ProjectMember,
    actor_membership: WorkspaceMember,
    request=None,
) -> None:
    _require_workspace_active(project.workspace)
    _require_project_not_archived(project)
    if target_member.project_id != project.id:
        raise ValidationError({"detail": "Member does not belong to this project."})

    if not user_can_manage_project(project, actor_membership):
        raise PermissionDenied("You do not have permission to remove project members.")

    removed_email = target_member.user.email
    if project.manager_id == target_member.user_id:
        project.manager = None
        project.save(update_fields=["manager", "updated_at"])

    target_member.delete()
    log_audit_event(
        action="project.member_removed",
        actor=actor_membership.user,
        workspace_id=project.workspace_id,
        target_type="Project",
        target_id=str(project.id),
        metadata={"user_email": removed_email},
        request=request,
    )
