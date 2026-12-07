from datetime import timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.projects.models import ProjectMember
from apps.projects.tests.factories import ProjectFactory, ProjectMemberFactory
from apps.tasks.models import Task
from apps.tasks.tasks import check_due_date_reminders_task
from apps.tasks.tests.factories import LabelFactory, TaskFactory
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestTaskLifecycleAndFeatures:
    def test_crud_assignees_labels_subtasks_progress_and_duplicate(self, api_client):
        owner = UserFactory(email="t_owner@example.com")
        dev = UserFactory(email="t_dev@example.com")
        outsider = UserFactory(email="t_outsider@example.com")

        ws = WorkspaceFactory(name="Task Corp", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=dev, role=WorkspaceMember.Role.MEMBER)
        project = ProjectFactory(workspace=ws, name="Backend", key="BE", created_by=owner)
        ProjectMemberFactory(project=project, user=dev, role=ProjectMember.Role.CONTRIBUTOR)

        api_client.force_authenticate(user=owner)

        # Create workspace label
        lbl_resp = api_client.post(
            reverse("workspace-labels", kwargs={"workspace_id": ws.id}),
            {"name": "bug", "color": "#ef4444"},
            format="json",
        )
        assert lbl_resp.status_code == 201
        label_id = lbl_resp.json()["id"]

        # Reject cross-tenant assignee
        bad_assignee = api_client.post(
            reverse("project-tasks", kwargs={"project_id": project.id}),
            {"title": "Bad", "assignee_ids": [str(outsider.id)]},
            format="json",
        )
        assert bad_assignee.status_code == 400

        # Create task with multiple assignees & label
        t1_resp = api_client.post(
            reverse("project-tasks", kwargs={"project_id": project.id}),
            {
                "title": "Implement JWT rotation",
                "priority": Task.Priority.HIGH,
                "estimated_hours": "4.50",
                "assignee_ids": [str(owner.id), str(dev.id)],
                "label_ids": [label_id],
            },
            format="json",
        )
        assert t1_resp.status_code == 201
        t1 = t1_resp.json()
        assert len(t1["assignees"]) == 2
        assert len(t1["labels"]) == 1

        # Create subtask under t1
        sub_resp = api_client.post(
            reverse("project-tasks", kwargs={"project_id": project.id}),
            {"title": "Write unit tests", "parent_task_id": t1["id"]},
            format="json",
        )
        assert sub_resp.status_code == 201
        sub_id = sub_resp.json()["id"]

        # Completing 1 of 2 tasks updates project.progress to 50%
        patch_resp = api_client.patch(
            reverse("task-detail", kwargs={"task_id": t1["id"]}),
            {"status": Task.Status.DONE},
            format="json",
        )
        assert patch_resp.status_code == 200
        project.refresh_from_db()
        assert project.progress == 50

        # Duplicate task preserves assignees/labels and resets status to todo
        dup_resp = api_client.post(reverse("task-duplicate", kwargs={"task_id": t1["id"]}))
        assert dup_resp.status_code == 201
        dup = dup_resp.json()
        assert dup["title"] == "Implement JWT rotation (Copy)"
        assert dup["status"] == Task.Status.TODO
        assert len(dup["assignees"]) == 2

        # Filter by assignee & label
        filtered = api_client.get(
            reverse("project-tasks", kwargs={"project_id": project.id}),
            {"assignee": str(dev.id), "label": label_id},
        )
        assert filtered.status_code == 200
        assert filtered.json()["count"] == 2  # t1 and its duplicate

        # Activity feed recorded creation & update
        act = api_client.get(reverse("task-activity", kwargs={"task_id": t1["id"]}))
        assert act.status_code == 200
        assert act.json()["count"] >= 2

        # Outsider gets 404 (tenant isolation)
        api_client.force_authenticate(user=outsider)
        assert (
            api_client.get(reverse("task-detail", kwargs={"task_id": sub_id})).status_code == 404
        )

    def test_dependencies_cycle_detection_and_time_tracking(self, api_client):
        owner = UserFactory(email="dep_owner@example.com")
        ws = WorkspaceFactory(name="Dep Corp", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        project = ProjectFactory(workspace=ws, name="Core", key="COR", created_by=owner)

        t_a = TaskFactory(project=project, title="Task A", reporter=owner)
        t_b = TaskFactory(project=project, title="Task B", reporter=owner)

        api_client.force_authenticate(user=owner)

        # A depends on B -> OK
        dep_resp = api_client.post(
            reverse("task-dependencies", kwargs={"task_id": t_a.id}),
            {"depends_on_id": str(t_b.id)},
            format="json",
        )
        assert dep_resp.status_code == 201
        dep_id = dep_resp.json()["id"]

        # B depends on A -> cyclic -> 400
        cyc_resp = api_client.post(
            reverse("task-dependencies", kwargs={"task_id": t_b.id}),
            {"depends_on_id": str(t_a.id)},
            format="json",
        )
        assert cyc_resp.status_code == 400

        # Remove dependency
        assert (
            api_client.delete(
                reverse(
                    "task-dependency-delete",
                    kwargs={"task_id": t_a.id, "dependency_id": dep_id},
                )
            ).status_code
            == 204
        )

        # Log two time entries and verify actual_hours sum
        e1 = api_client.post(
            reverse("task-time-entries", kwargs={"task_id": t_a.id}),
            {"hours": "1.50", "note": "Initial setup"},
            format="json",
        )
        assert e1.status_code == 201
        e2 = api_client.post(
            reverse("task-time-entries", kwargs={"task_id": t_a.id}),
            {"hours": "2.25", "note": "Tests"},
            format="json",
        )
        assert e2.status_code == 201
        t_a.refresh_from_db()
        assert t_a.actual_hours == Decimal("3.75")

        # Deleting one entry recalculates actual_hours
        assert (
            api_client.delete(
                reverse(
                    "task-time-entry-delete",
                    kwargs={"task_id": t_a.id, "entry_id": e1.json()["id"]},
                )
            ).status_code
            == 204
        )
        t_a.refresh_from_db()
        assert t_a.actual_hours == Decimal("2.25")

    def test_bulk_operations_guest_rbac_and_due_date_reminders(self, api_client):
        owner = UserFactory(email="blk_owner@example.com")
        guest = UserFactory(email="blk_guest@example.com")
        ws = WorkspaceFactory(name="Bulk Co", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=guest, role=WorkspaceMember.Role.GUEST)
        project = ProjectFactory(workspace=ws, name="Ops", key="OPS", created_by=owner)
        ProjectMemberFactory(project=project, user=guest, role=ProjectMember.Role.GUEST)

        t1 = TaskFactory(
            project=project,
            title="Overdue task",
            due_date=timezone.localdate() - timedelta(days=1),
            reporter=owner,
        )
        t2 = TaskFactory(project=project, title="Second task", reporter=owner)

        # Guest can view but cannot create or edit
        api_client.force_authenticate(user=guest)
        assert (
            api_client.get(reverse("task-detail", kwargs={"task_id": t1.id})).status_code == 200
        )
        assert (
            api_client.post(
                reverse("project-tasks", kwargs={"project_id": project.id}),
                {"title": "Guest task"},
                format="json",
            ).status_code
            == 403
        )
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": t1.id}),
                {"title": "Edited by guest"},
                format="json",
            ).status_code
            == 403
        )

        # Owner bulk-updates both tasks with assignee & priority
        api_client.force_authenticate(user=owner)
        bulk_resp = api_client.post(
            reverse("project-tasks-bulk", kwargs={"project_id": project.id}),
            {
                "task_ids": [str(t1.id), str(t2.id)],
                "action": "update",
                "priority": Task.Priority.URGENT,
                "assignee_id": str(owner.id),
            },
            format="json",
        )
        assert bulk_resp.status_code == 200
        assert bulk_resp.json()["affected"] == 2

        # Due-date reminder Celery task emails assignee for overdue t1
        sent = check_due_date_reminders_task()
        assert sent == 1
        assert len(mail.outbox) == 1
        assert "Overdue" in mail.outbox[0].subject

        # Bulk delete
        del_resp = api_client.post(
            reverse("project-tasks-bulk", kwargs={"project_id": project.id}),
            {"task_ids": [str(t1.id), str(t2.id)], "action": "delete"},
            format="json",
        )
        assert del_resp.status_code == 200
        assert Task.objects.filter(project=project).count() == 0

        # Cross-tenant label rejected
        other_label = LabelFactory(name="foreign")
        bad_lbl = api_client.post(
            reverse("project-tasks", kwargs={"project_id": project.id}),
            {"title": "With bad label", "label_ids": [str(other_label.id)]},
            format="json",
        )
        assert bad_lbl.status_code == 400
