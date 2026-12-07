from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.ai_assistant.models import AIGeneration
from apps.audit.models import AuditLog
from apps.projects.models import ProjectMember
from apps.projects.tests.factories import ProjectFactory, ProjectMemberFactory
from apps.tasks.models import Task, TaskDependency, TimeEntry
from apps.tasks.tests.factories import TaskFactory
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestAIAssistantAPI:
    def test_all_six_ai_features_review_before_save_and_history(self, api_client):
        owner = UserFactory(email="ai_owner@example.com")
        ws = WorkspaceFactory(name="AI Corp", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        project = ProjectFactory(
            workspace=ws,
            name="Billing Revamp",
            key="BILL",
            description="Rebuild invoice API. Add Stripe webhooks. Fix security audit findings.",
            created_by=owner,
            manager=owner,
        )
        ProjectMemberFactory(project=project, user=owner, role=ProjectMember.Role.MANAGER)

        today = timezone.localdate()
        t_overdue = TaskFactory(
            project=project,
            title="Fix webhook signature verification",
            status=Task.Status.TODO,
            priority=Task.Priority.LOW,
            due_date=today - timedelta(days=2),
            reporter=owner,
        )
        t_blocked = TaskFactory(
            project=project,
            title="Finalize tax calculation",
            status=Task.Status.BLOCKED,
            priority=Task.Priority.MEDIUM,
            due_date=today + timedelta(days=2),
            reporter=owner,
        )
        t_prereq = TaskFactory(
            project=project,
            title="Upgrade ledger schema",
            status=Task.Status.IN_PROGRESS,
            due_date=today + timedelta(days=5),
            reporter=owner,
        )
        TaskDependency.objects.create(task=t_blocked, depends_on=t_prereq)
        t_done = TaskFactory(
            project=project,
            title="Migrate customer table",
            status=Task.Status.DONE,
            completed_at=timezone.now() - timedelta(days=1),
            reporter=owner,
        )
        TimeEntry.objects.create(task=t_done, user=owner, hours=Decimal("3.50"), logged_date=today)

        api_client.force_authenticate(user=owner)

        # 1. Generate tasks (does NOT auto-create tasks in DB)
        initial_count = Task.objects.filter(project=project).count()
        gen_resp = api_client.post(
            reverse("ai-generate-tasks", kwargs={"project_id": project.id}),
            {"max_tasks": 5},
            format="json",
        )
        assert gen_resp.status_code == 200
        suggested = gen_resp.json()["output_data"]["suggested_tasks"]
        assert 1 <= len(suggested) <= 5
        assert Task.objects.filter(project=project).count() == initial_count

        # Apply 2 reviewed tasks -> creates them via standard task service
        apply_resp = api_client.post(
            reverse("ai-apply-tasks", kwargs={"project_id": project.id}),
            {"tasks": suggested[:2]},
            format="json",
        )
        assert apply_resp.status_code == 201
        assert len(apply_resp.json()) == 2
        assert Task.objects.filter(project=project).count() == initial_count + 2

        # 2. Suggest priorities
        prio_resp = api_client.post(
            reverse("ai-suggest-priorities", kwargs={"project_id": project.id})
        )
        assert prio_resp.status_code == 200
        suggestions = prio_resp.json()["output_data"]["suggestions"]
        overdue_sugg = next(s for s in suggestions if s["task_id"] == str(t_overdue.id))
        assert overdue_sugg["suggested_priority"] == Task.Priority.URGENT
        assert overdue_sugg["changed"] is True

        # 3. Generate task description
        desc_resp = api_client.post(
            reverse("ai-generate-description", kwargs={"project_id": project.id}),
            {"title": "Add idempotency keys to checkout", "context": "Prevent double charges"},
            format="json",
        )
        assert desc_resp.status_code == 200
        assert "Acceptance Criteria" in desc_resp.json()["output_data"]["description"]

        # 4. Summarize project progress
        sum_resp = api_client.post(
            reverse("ai-summarize-progress", kwargs={"project_id": project.id})
        )
        assert sum_resp.status_code == 200
        metrics = sum_resp.json()["output_data"]["metrics"]
        assert metrics["blocked_tasks"] == 1
        assert metrics["overdue_tasks"] >= 1

        # 5. Identify deadline risks
        risk_resp = api_client.post(
            reverse("ai-deadline-risks", kwargs={"project_id": project.id})
        )
        assert risk_resp.status_code == 200
        categories = {r["category"] for r in risk_resp.json()["output_data"]["risks"]}
        assert "overdue" in categories
        assert "blocked" in categories
        assert "dependency_conflict" in categories

        # 6. Generate weekly report
        rep_resp = api_client.post(
            reverse("ai-weekly-report", kwargs={"project_id": project.id})
        )
        assert rep_resp.status_code == 200
        rep_out = rep_resp.json()["output_data"]
        assert "Migrate customer table" in rep_out["completed_tasks"]
        assert rep_out["hours_logged"] == "3.50"
        assert "# Weekly Project Report" in rep_out["markdown"]

        # History & audit records
        assert AIGeneration.objects.filter(project=project).count() == 6
        assert AuditLog.objects.filter(action="ai.weekly_report", workspace_id=ws.id).exists()

        proj_hist = api_client.get(reverse("ai-project-history", kwargs={"project_id": project.id}))
        assert proj_hist.status_code == 200
        assert proj_hist.json()["count"] == 6

        ws_hist = api_client.get(reverse("ai-workspace-history", kwargs={"workspace_id": ws.id}))
        assert ws_hist.status_code == 200
        assert ws_hist.json()["count"] == 6

    def test_ai_rbac_tenant_isolation_and_provider_fallback(self, api_client, settings):
        owner = UserFactory(email="ai2_owner@example.com")
        guest = UserFactory(email="ai2_guest@example.com")
        outsider = UserFactory(email="ai2_outsider@example.com")

        ws = WorkspaceFactory(name="Sec Corp", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=guest, role=WorkspaceMember.Role.GUEST)
        project = ProjectFactory(
            workspace=ws,
            name="Secret Roadmap",
            key="SEC",
            description="Launch zero-trust auth.",
            created_by=owner,
        )
        ProjectMemberFactory(project=project, user=guest, role=ProjectMember.Role.GUEST)

        # Guest cannot invoke AI endpoints (403)
        api_client.force_authenticate(user=guest)
        assert (
            api_client.post(
                reverse("ai-summarize-progress", kwargs={"project_id": project.id})
            ).status_code
            == 403
        )
        assert (
            api_client.get(
                reverse("ai-workspace-history", kwargs={"workspace_id": ws.id})
            ).status_code
            == 403
        )

        # Outsider gets 404 (tenant isolation)
        api_client.force_authenticate(user=outsider)
        assert (
            api_client.post(
                reverse("ai-summarize-progress", kwargs={"project_id": project.id})
            ).status_code
            == 404
        )

        # Provider outage gracefully falls back to heuristic engine
        settings.AI_PROVIDER = "openai"
        settings.AI_API_KEY = "sk-test-invalid"
        api_client.force_authenticate(user=owner)
        with patch("apps.ai_assistant.providers._post_json", side_effect=TimeoutError("timeout")):
            resp = api_client.post(
                reverse("ai-generate-description", kwargs={"project_id": project.id}),
                {"title": "Implement SSO"},
                format="json",
            )
        assert resp.status_code == 200
        assert resp.json()["provider"] == "heuristic"
        assert "Implement SSO" in resp.json()["output_data"]["description"]
