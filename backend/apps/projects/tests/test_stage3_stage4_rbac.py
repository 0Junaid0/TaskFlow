import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.projects.models import ProjectMember
from apps.projects.tests.factories import ProjectFactory, ProjectMemberFactory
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
        ProjectMemberFactory(project=project, user=member1, role=ProjectMember.Role.CONTRIBUTOR)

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

    def test_strict_project_membership_creator_only_edit_and_protected_removal(self, api_client):
        owner = UserFactory(email="strict_owner@example.com")
        admin = UserFactory(email="strict_admin@example.com")
        pm = UserFactory(email="strict_pm@example.com")
        member = UserFactory(email="strict_member@example.com")
        padmin = UserFactory(
            email="strict_padmin@example.com",
            platform_role=User.PlatformRole.PLATFORM_ADMIN,
        )

        ws = WorkspaceFactory(name="Strict Co", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=admin, role=WorkspaceMember.Role.ADMIN)
        WorkspaceMemberFactory(workspace=ws, user=pm, role=WorkspaceMember.Role.PROJECT_MANAGER)
        WorkspaceMemberFactory(workspace=ws, user=member, role=WorkspaceMember.Role.MEMBER)
        WorkspaceMemberFactory(workspace=ws, user=padmin, role=WorkspaceMember.Role.ADMIN)

        project = ProjectFactory(
            workspace=ws, name="Protected Proj", key="PRT", manager=pm, created_by=owner
        )
        owner_pm = ProjectMemberFactory(
            project=project, user=owner, role=ProjectMember.Role.MANAGER
        )
        admin_pm = ProjectMemberFactory(
            project=project, user=admin, role=ProjectMember.Role.MANAGER
        )
        ProjectMemberFactory(project=project, user=pm, role=ProjectMember.Role.MANAGER)
        task = TaskFactory(project=project, title="Secret task", reporter=owner)

        # Rule 1 & 2: Member NOT added to project cannot list or access project or its tasks (404)
        api_client.force_authenticate(user=member)
        assert (
            api_client.get(reverse("workspace-projects", kwargs={"workspace_id": ws.id})).json()[
                "count"
            ]
            == 0
        )
        assert (
            api_client.get(reverse("project-detail", kwargs={"project_id": project.id})).status_code
            == 404
        )
        assert (
            api_client.get(reverse("task-detail", kwargs={"task_id": task.id})).status_code == 404
        )

        # Add member -> member can access; remove member -> member immediately gets 404 again
        member_pm = ProjectMemberFactory(
            project=project, user=member, role=ProjectMember.Role.CONTRIBUTOR
        )
        assert (
            api_client.get(reverse("project-detail", kwargs={"project_id": project.id})).status_code
            == 200
        )
        api_client.force_authenticate(user=pm)
        assert (
            api_client.delete(
                reverse(
                    "project-member-remove",
                    kwargs={"project_id": project.id, "member_id": member_pm.id},
                )
            ).status_code
            == 204
        )
        api_client.force_authenticate(user=member)
        assert (
            api_client.get(reverse("project-detail", kwargs={"project_id": project.id})).status_code
            == 404
        )
        assert (
            api_client.get(reverse("task-detail", kwargs={"task_id": task.id})).status_code == 404
        )

        # Rule 3: PM cannot remove Owner, Admin, or project creator (403)
        api_client.force_authenticate(user=pm)
        assert (
            api_client.delete(
                reverse(
                    "project-member-remove",
                    kwargs={"project_id": project.id, "member_id": owner_pm.id},
                )
            ).status_code
            == 403
        )
        assert (
            api_client.delete(
                reverse(
                    "project-member-remove",
                    kwargs={"project_id": project.id, "member_id": admin_pm.id},
                )
            ).status_code
            == 403
        )

        # Workspace Owner CAN remove Admin from project (204)
        api_client.force_authenticate(user=owner)
        assert (
            api_client.delete(
                reverse(
                    "project-member-remove",
                    kwargs={"project_id": project.id, "member_id": admin_pm.id},
                )
            ).status_code
            == 204
        )

        # Rule 4: Only the project creator (owner) can PATCH project details; Admin & PM get 403
        for non_creator in (admin, pm):
            api_client.force_authenticate(user=non_creator)
            assert (
                api_client.patch(
                    reverse("project-detail", kwargs={"project_id": project.id}),
                    {"name": "Unauthorized Rename"},
                    format="json",
                ).status_code
                == 403
            )
        api_client.force_authenticate(user=owner)
        assert (
            api_client.patch(
                reverse("project-detail", kwargs={"project_id": project.id}),
                {"name": "Creator Rename"},
                format="json",
            ).status_code
            == 200
        )

    def test_pm_progress_only_project_team_assignees_role_update_and_completion_log(
        self, api_client
    ):
        owner = UserFactory(email="c6_owner@example.com")
        pm = UserFactory(email="c6_pm@example.com")
        team_member = UserFactory(email="c6_member@example.com")
        non_project_member = UserFactory(email="c6_other@example.com")

        ws = WorkspaceFactory(name="Workflow Co", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=pm, role=WorkspaceMember.Role.PROJECT_MANAGER)
        WorkspaceMemberFactory(workspace=ws, user=team_member, role=WorkspaceMember.Role.MEMBER)
        WorkspaceMemberFactory(
            workspace=ws, user=non_project_member, role=WorkspaceMember.Role.MEMBER
        )

        # Owner creates project assigning pm as manager -> pm is auto-added to ProjectMember
        api_client.force_authenticate(user=owner)
        p_resp = api_client.post(
            reverse("workspace-projects", kwargs={"workspace_id": ws.id}),
            {"name": "Release 1", "key": "REL", "manager_id": str(pm.id)},
            format="json",
        )
        assert p_resp.status_code == 201
        project_id = p_resp.json()["id"]
        assert ProjectMember.objects.filter(project_id=project_id, user=pm).exists()

        # Add team_member to project team
        add_resp = api_client.post(
            reverse("project-members", kwargs={"project_id": project_id}),
            {"user_id": str(team_member.id), "role": ProjectMember.Role.CONTRIBUTOR},
            format="json",
        )
        assert add_resp.status_code == 201
        tm_id = add_resp.json()["id"]

        # PM can update project progress (200) but NOT project name (403)
        api_client.force_authenticate(user=pm)
        assert (
            api_client.patch(
                reverse("project-detail", kwargs={"project_id": project_id}),
                {"progress": 70},
                format="json",
            ).status_code
            == 200
        )
        assert (
            api_client.patch(
                reverse("project-detail", kwargs={"project_id": project_id}),
                {"name": "PM Rename", "progress": 80},
                format="json",
            ).status_code
            == 403
        )

        # PM can update team_member's project role (PATCH /members/<id>/)
        role_resp = api_client.patch(
            reverse(
                "project-member-remove",
                kwargs={"project_id": project_id, "member_id": tm_id},
            ),
            {"role": ProjectMember.Role.VIEWER},
            format="json",
        )
        assert role_resp.status_code == 200
        assert role_resp.json()["role"] == ProjectMember.Role.VIEWER

        # Assigning a task to a workspace user NOT in the project team is rejected (400)
        assert (
            api_client.post(
                reverse("project-tasks", kwargs={"project_id": project_id}),
                {"title": "Bad assign", "assignee_ids": [str(non_project_member.id)]},
                format="json",
            ).status_code
            == 400
        )

        # Assigning to team_member succeeds, and marking Done logs task.completed with actor
        t_resp = api_client.post(
            reverse("project-tasks", kwargs={"project_id": project_id}),
            {"title": "Ship release", "assignee_ids": [str(team_member.id)]},
            format="json",
        )
        assert t_resp.status_code == 201
        task_id = t_resp.json()["id"]

        api_client.force_authenticate(user=team_member)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"status": Task.Status.DONE},
                format="json",
            ).status_code
            == 200
        )
        act_resp = api_client.get(reverse("task-activity", kwargs={"task_id": task_id}))
        completed_entries = [
            item for item in act_resp.json()["results"] if item["action"] == "task.completed"
        ]
        assert len(completed_entries) == 1
        assert completed_entries[0]["actor_email"] == "c6_member@example.com"

    def test_task_detail_edit_rbac_and_self_unassignment_rules(self, api_client):
        from apps.tasks.models import TaskAssignee

        owner = UserFactory(email="t2_owner@example.com")
        admin = UserFactory(email="t2_admin@example.com")
        pm = UserFactory(email="t2_pm@example.com")
        creator_member = UserFactory(email="t2_creator@example.com")
        other_member = UserFactory(email="t2_other@example.com")

        ws = WorkspaceFactory(name="Task RBAC Co", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=admin, role=WorkspaceMember.Role.ADMIN)
        WorkspaceMemberFactory(workspace=ws, user=pm, role=WorkspaceMember.Role.PROJECT_MANAGER)
        WorkspaceMemberFactory(
            workspace=ws, user=creator_member, role=WorkspaceMember.Role.MEMBER
        )
        WorkspaceMemberFactory(workspace=ws, user=other_member, role=WorkspaceMember.Role.MEMBER)

        project = ProjectFactory(
            workspace=ws, name="Core", key="CORE", created_by=owner, manager=pm
        )
        ProjectMemberFactory(project=project, user=owner, role=ProjectMember.Role.MANAGER)
        ProjectMemberFactory(project=project, user=admin, role=ProjectMember.Role.CONTRIBUTOR)
        pm_membership = ProjectMemberFactory(
            project=project, user=pm, role=ProjectMember.Role.MANAGER
        )
        creator_pm = ProjectMemberFactory(
            project=project, user=creator_member, role=ProjectMember.Role.CONTRIBUTOR
        )
        other_pm = ProjectMemberFactory(
            project=project, user=other_member, role=ProjectMember.Role.CONTRIBUTOR
        )

        # creator_member creates a task assigned to themselves, pm, and other_member
        api_client.force_authenticate(user=creator_member)
        t_resp = api_client.post(
            reverse("project-tasks", kwargs={"project_id": project.id}),
            {"title": "Auth flow", "description": "Initial"},
            format="json",
        )
        assert t_resp.status_code == 201
        task_id = t_resp.json()["id"]

        # PM assigns pm, creator_member, and other_member
        api_client.force_authenticate(user=pm)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"assignee_ids": [str(pm.id), str(creator_member.id), str(other_member.id)]},
                format="json",
            ).status_code
            == 200
        )

        # 1. Task details can ONLY be edited by task creator, workspace owner, and project manager
        # other_member (regular member, not creator) cannot change title/priority (403)
        api_client.force_authenticate(user=other_member)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"title": "Member hijack"},
                format="json",
            ).status_code
            == 403
        )
        # other_member CAN still update status (e.g. Mark Complete)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"status": Task.Status.IN_PROGRESS},
                format="json",
            ).status_code
            == 200
        )

        # Workspace Admin (not creator, not owner, not PM) cannot change task details (403)
        api_client.force_authenticate(user=admin)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"priority": Task.Priority.URGENT},
                format="json",
            ).status_code
            == 403
        )

        # Task creator, PM, and Workspace Owner CAN change task details (200)
        api_client.force_authenticate(user=creator_member)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"title": "Auth flow v2"},
                format="json",
            ).status_code
            == 200
        )
        api_client.force_authenticate(user=pm)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"priority": Task.Priority.HIGH},
                format="json",
            ).status_code
            == 200
        )
        api_client.force_authenticate(user=owner)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"description": "Updated by owner"},
                format="json",
            ).status_code
            == 200
        )

        # 2. Assigned person CANNOT remove themselves from the assigned task (403)
        api_client.force_authenticate(user=pm)
        assert (
            api_client.patch(
                reverse("task-detail", kwargs={"task_id": task_id}),
                {"assignee_ids": [str(creator_member.id), str(other_member.id)]},
                format="json",
            ).status_code
            == 403
        )
        assert TaskAssignee.objects.filter(task_id=task_id, user=pm).exists()

        # 3. Removing a member from the project removes their task assignments
        api_client.force_authenticate(user=owner)
        assert (
            api_client.delete(
                reverse(
                    "project-member-remove",
                    kwargs={"project_id": project.id, "member_id": creator_pm.id},
                )
            ).status_code
            == 204
        )
        assert not TaskAssignee.objects.filter(task_id=task_id, user=creator_member).exists()

        # 4. A member removing themselves (leaving the project) removes their task assignments
        api_client.force_authenticate(user=other_member)
        assert (
            api_client.delete(
                reverse(
                    "project-member-remove",
                    kwargs={"project_id": project.id, "member_id": other_pm.id},
                )
            ).status_code
            == 204
        )
        assert not ProjectMember.objects.filter(id=other_pm.id).exists()
        assert not TaskAssignee.objects.filter(task_id=task_id, user=other_member).exists()
        # PM is still assigned
        assert TaskAssignee.objects.filter(task_id=task_id, user=pm).exists()
        assert ProjectMember.objects.filter(id=pm_membership.id).exists()
