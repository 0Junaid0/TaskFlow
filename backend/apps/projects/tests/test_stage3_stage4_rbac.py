import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.projects.models import ProjectMember
from apps.projects.tests.factories import ProjectFactory
from apps.tasks.models import Task
from apps.tasks.tests.factories import TaskFactory
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestStage3GuestIsolationAndPersonalMode:
    def test_guest_sees_only_invited_projects_and_respects_per_project_flags(
        self, api_client, settings, tmp_path
    ):
        settings.MEDIA_ROOT = tmp_path
        owner = UserFactory(email="g_owner@example.com")
        guest = UserFactory(email="g_ext@example.com")
        ws = WorkspaceFactory(name="Agency", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)

        p_invited = ProjectFactory(workspace=ws, name="Client Portal", key="CLI", created_by=owner)
        p_secret = ProjectFactory(workspace=ws, name="Internal Ops", key="INT", created_by=owner)
        task_in_invited = TaskFactory(project=p_invited, title="Review copy", reporter=owner)

        # Invite external guest specifically to p_invited with upload allowed & comments allowed
        api_client.force_authenticate(user=owner)
        inv_resp = api_client.post(
            reverse("project-invitations", kwargs={"project_id": p_invited.id}),
            {
                "email": "g_ext@example.com",
                "role": ProjectMember.Role.GUEST,
                "can_comment": True,
                "can_upload_attachments": True,
            },
            format="json",
        )
        assert inv_resp.status_code == 201
        raw_token = inv_resp.json()["token"]

        # Guest accepts invitation
        api_client.force_authenticate(user=guest)
        acc = api_client.post(
            reverse("project-invitation-accept"),
            {"token": raw_token},
            format="json",
        )
        assert acc.status_code == 200

        # Guest sees ONLY p_invited in workspace project list, NOT p_secret
        list_resp = api_client.get(reverse("workspace-projects", kwargs={"workspace_id": ws.id}))
        assert list_resp.status_code == 200
        assert [p["id"] for p in list_resp.json()["results"]] == [str(p_invited.id)]

        # Guest gets 404 on p_secret (IDOR protection)
        assert (
            api_client.get(
                reverse("project-detail", kwargs={"project_id": p_secret.id})
            ).status_code
            == 404
        )
        # Guest is blocked from internal workspace analytics (403)
        assert (
            api_client.get(
                reverse("workspace-analytics-dashboard", kwargs={"workspace_id": ws.id})
            ).status_code
            == 403
        )
        # Guest CAN upload attachment on p_invited because can_upload_attachments=True
        f = SimpleUploadedFile("feedback.txt", b"looks great", content_type="text/plain")
        assert (
            api_client.post(
                reverse("task-attachments", kwargs={"task_id": task_in_invited.id}),
                {"file": f},
                format="multipart",
            ).status_code
            == 201
        )

    def test_personal_projects_and_personal_analytics_are_completely_isolated(self, api_client):
        alice = UserFactory(email="alice_ind@example.com")
        bob = UserFactory(email="bob_ind@example.com")

        # Alice creates personal project + task
        api_client.force_authenticate(user=alice)
        p_resp = api_client.post(
            reverse("personal-projects"),
            {"name": "My Thesis", "key": "THS"},
            format="json",
        )
        assert p_resp.status_code == 201
        pid = p_resp.json()["id"]
        assert p_resp.json()["is_personal"] is True

        t_resp = api_client.post(
            reverse("project-tasks", kwargs={"project_id": pid}),
            {"title": "Draft chapter 1", "status": Task.Status.BLOCKED},
            format="json",
        )
        assert t_resp.status_code == 201
        assert t_resp.json()["status"] == Task.Status.BLOCKED
        tid = t_resp.json()["id"]

        # Alice's personal analytics shows 1 personal project & 1 task
        an = api_client.get(reverse("personal-analytics-dashboard"))
        assert an.status_code == 200
        assert an.json()["summary"]["total_projects"] == 1
        assert an.json()["summary"]["total_tasks"] == 1

        # Bob cannot access Alice's personal project or task (404)
        api_client.force_authenticate(user=bob)
        assert (
            api_client.get(reverse("project-detail", kwargs={"project_id": pid})).status_code == 404
        )
        assert api_client.get(reverse("task-detail", kwargs={"task_id": tid})).status_code == 404
        assert api_client.get(reverse("personal-projects")).json()["count"] == 0


@pytest.mark.django_db
class TestStage4TaskPoliciesAndBlockedStatus:
    def test_member_cannot_assign_tasks_to_others_by_default(self, api_client):
        owner = UserFactory(email="pol_owner@example.com")
        member1 = UserFactory(email="pol_m1@example.com")
        member2 = UserFactory(email="pol_m2@example.com")
        ws = WorkspaceFactory(name="Policy Corp", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=member1, role=WorkspaceMember.Role.MEMBER)
        WorkspaceMemberFactory(workspace=ws, user=member2, role=WorkspaceMember.Role.MEMBER)
        project = ProjectFactory(workspace=ws, name="Strict", key="STR", created_by=owner)

        api_client.force_authenticate(user=member1)
        # Member1 cannot assign a task to Member2 by default (403)
        resp = api_client.post(
            reverse("project-tasks", kwargs={"project_id": project.id}),
            {"title": "Delegate work", "assignee_ids": [str(member2.id)]},
            format="json",
        )
        assert resp.status_code == 403

        # Member1 CAN assign a task to themselves and mark it blocked
        ok = api_client.post(
            reverse("project-tasks", kwargs={"project_id": project.id}),
            {
                "title": "My own work",
                "status": Task.Status.BLOCKED,
                "assignee_ids": [str(member1.id)],
            },
            format="json",
        )
        assert ok.status_code == 201
        assert ok.json()["status"] == Task.Status.BLOCKED
