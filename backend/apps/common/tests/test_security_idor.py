import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.collaboration.models import TaskComment
from apps.notifications.models import Notification
from apps.projects.models import ProjectMember
from apps.projects.tests.factories import ProjectFactory, ProjectMemberFactory
from apps.tasks.tests.factories import TaskFactory
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestCrossTenantSecurityAndIDOR:
    """End-to-end verification that IDOR / cross-tenant URL guessing is blocked across all apps."""

    def test_unauthenticated_access_blocked_everywhere(self, api_client):
        protected_urls = [
            reverse("auth-me"),
            reverse("workspace-list-create"),
            reverse("personal-projects"),
            reverse("personal-analytics-dashboard"),
            reverse("notification-list"),
            reverse("platform-analytics"),
        ]
        for url in protected_urls:
            assert api_client.get(url).status_code == 401

    def test_cross_tenant_idor_returns_404_across_all_resources(self, api_client):
        victim = UserFactory(email="victim@example.com")
        attacker = UserFactory(email="attacker@example.com")

        victim_ws = WorkspaceFactory(name="Victim Org", created_by=victim)
        WorkspaceMemberFactory(workspace=victim_ws, user=victim, role=WorkspaceMember.Role.OWNER)

        attacker_ws = WorkspaceFactory(name="Attacker Org", created_by=attacker)
        WorkspaceMemberFactory(
            workspace=attacker_ws, user=attacker, role=WorkspaceMember.Role.OWNER
        )

        victim_project = ProjectFactory(
            workspace=victim_ws, name="Private Launch", key="PRIV", created_by=victim
        )
        ProjectMemberFactory(project=victim_project, user=victim, role=ProjectMember.Role.MANAGER)

        victim_personal = ProjectFactory(
            workspace=None,
            is_personal=True,
            personal_owner=victim,
            is_private=True,
            name="Personal Vault",
            key="PVLT",
            created_by=victim,
        )

        victim_task = TaskFactory(project=victim_project, title="Secret Task", reporter=victim)
        victim_comment = TaskComment.objects.create(
            task=victim_task, author=victim, body="Confidential note"
        )
        victim_notif = Notification.objects.create(
            recipient=victim,
            workspace=victim_ws,
            event_type=Notification.EventType.TASK_ASSIGNED,
            title="Secret notification",
        )

        api_client.force_authenticate(user=attacker)

        # Workspace endpoints
        assert (
            api_client.get(
                reverse("workspace-detail", kwargs={"workspace_id": victim_ws.id})
            ).status_code
            == 404
        )
        assert (
            api_client.get(
                reverse("workspace-projects", kwargs={"workspace_id": victim_ws.id})
            ).status_code
            == 404
        )
        assert (
            api_client.get(
                reverse("workspace-analytics-dashboard", kwargs={"workspace_id": victim_ws.id})
            ).status_code
            == 404
        )
        assert (
            api_client.get(
                reverse("ai-workspace-history", kwargs={"workspace_id": victim_ws.id})
            ).status_code
            == 404
        )

        # Project & personal project endpoints
        assert (
            api_client.get(
                reverse("project-detail", kwargs={"project_id": victim_project.id})
            ).status_code
            == 404
        )
        assert (
            api_client.get(
                reverse("project-detail", kwargs={"project_id": victim_personal.id})
            ).status_code
            == 404
        )
        assert (
            api_client.post(
                reverse("ai-weekly-report", kwargs={"project_id": victim_project.id})
            ).status_code
            == 404
        )

        # Task, comment, and notification endpoints
        assert (
            api_client.get(reverse("task-detail", kwargs={"task_id": victim_task.id})).status_code
            == 404
        )
        assert (
            api_client.get(
                reverse("task-comments", kwargs={"task_id": victim_task.id})
            ).status_code
            == 404
        )
        assert (
            api_client.delete(
                reverse("comment-detail", kwargs={"comment_id": victim_comment.id})
            ).status_code
            == 404
        )
        assert (
            api_client.post(
                reverse("notification-mark-read", kwargs={"notification_id": victim_notif.id})
            ).status_code
            == 404
        )

        # Non-platform-admin blocked from Platform Admin API (403)
        assert api_client.get(reverse("platform-analytics")).status_code == 403
        assert api_client.get(reverse("platform-users")).status_code == 403
        assert api_client.get(reverse("platform-audit-logs")).status_code == 403
