from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.projects.models import Project
from apps.projects.tests.factories import ProjectFactory
from apps.tasks.models import Task, TaskAssignee
from apps.tasks.tests.factories import TaskFactory
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestWorkspaceAnalytics:
    def test_analytics_metrics_project_filter_and_tenant_isolation(self, api_client):
        owner = UserFactory(email="an_owner@example.com")
        dev = UserFactory(email="an_dev@example.com")
        outsider = UserFactory(email="an_outsider@example.com")

        ws = WorkspaceFactory(name="Analytics Corp", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=dev, role=WorkspaceMember.Role.MEMBER)

        other_ws = WorkspaceFactory(name="Other Corp", created_by=outsider)
        WorkspaceMemberFactory(workspace=other_ws, user=outsider, role=WorkspaceMember.Role.OWNER)
        other_proj = ProjectFactory(workspace=other_ws, name="Foreign", key="FOR")
        TaskFactory(project=other_proj, status=Task.Status.DONE, completed_at=timezone.now())

        p_active = ProjectFactory(
            workspace=ws, name="Core", key="COR", status=Project.Status.ACTIVE, progress=50
        )
        p_done = ProjectFactory(
            workspace=ws, name="Legacy", key="LEG", status=Project.Status.COMPLETED, progress=100
        )

        # 3 tasks in ws: 1 done today, 1 overdue in_progress assigned to dev, 1 todo unassigned
        t_done = TaskFactory(
            project=p_active,
            status=Task.Status.DONE,
            priority=Task.Priority.HIGH,
            completed_at=timezone.now(),
        )
        t_overdue = TaskFactory(
            project=p_active,
            status=Task.Status.IN_PROGRESS,
            priority=Task.Priority.URGENT,
            due_date=timezone.localdate() - timedelta(days=2),
        )
        TaskFactory(
            project=p_done,
            status=Task.Status.TODO,
            priority=Task.Priority.LOW,
        )
        TaskAssignee.objects.create(task=t_done, user=owner, assigned_by=owner)
        TaskAssignee.objects.create(task=t_overdue, user=dev, assigned_by=owner)

        api_client.force_authenticate(user=owner)
        resp = api_client.get(
            reverse("workspace-analytics-dashboard", kwargs={"workspace_id": ws.id})
        )
        assert resp.status_code == 200
        data = resp.json()

        summary = data["summary"]
        assert summary["total_projects"] == 2
        assert summary["active_projects"] == 1
        assert summary["completed_projects"] == 1
        assert summary["total_tasks"] == 3
        assert summary["completed_tasks"] == 1
        assert summary["overdue_tasks"] == 1
        assert summary["assigned_tasks"] == 2
        assert summary["my_assigned_tasks"] == 1
        assert summary["completed_last_7_days"] == 1
        assert len(data["weekly_trend"]) == 7

        status_map = {item["status"]: item["count"] for item in data["tasks_by_status"]}
        assert status_map["done"] == 1
        assert status_map["in_progress"] == 1
        assert status_map["todo"] == 1

        priority_map = {item["priority"]: item["count"] for item in data["tasks_by_priority"]}
        assert priority_map["urgent"] == 1
        assert priority_map["high"] == 1
        assert priority_map["low"] == 1

        workload_map = {item["email"]: item for item in data["team_workload"]}
        assert workload_map["an_dev@example.com"]["overdue"] == 1
        assert workload_map["an_owner@example.com"]["completed"] == 1

        # Scoped to p_active returns only 2 tasks
        scoped = api_client.get(
            reverse("workspace-analytics-dashboard", kwargs={"workspace_id": ws.id}),
            {"project_id": str(p_active.id)},
        )
        assert scoped.status_code == 200
        assert scoped.json()["summary"]["total_tasks"] == 2

        # Foreign project_id rejected with 404
        foreign_proj_resp = api_client.get(
            reverse("workspace-analytics-dashboard", kwargs={"workspace_id": ws.id}),
            {"project_id": str(other_proj.id)},
        )
        assert foreign_proj_resp.status_code == 404

        # Outsider blocked from workspace analytics (404)
        api_client.force_authenticate(user=outsider)
        assert (
            api_client.get(
                reverse("workspace-analytics-dashboard", kwargs={"workspace_id": ws.id})
            ).status_code
            == 404
        )
