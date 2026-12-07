import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.projects.models import Project, ProjectMember
from apps.projects.tests.factories import ProjectFactory
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestProjectCRUDAndTenantIsolation:
    def test_create_filter_update_archive_and_delete_project(self, api_client):
        owner = UserFactory(email="p_owner@example.com")
        outsider = UserFactory(email="p_outsider@example.com")
        ws = WorkspaceFactory(name="Prod Eng", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)

        api_client.force_authenticate(user=owner)

        # Date validation rejects deadline before start_date
        bad_date = api_client.post(
            reverse("workspace-projects", kwargs={"workspace_id": ws.id}),
            {
                "name": "Q3 Launch",
                "start_date": "2026-09-10",
                "deadline": "2026-09-01",
            },
            format="json",
        )
        assert bad_date.status_code == 400

        # Create project with explicit key
        create_resp = api_client.post(
            reverse("workspace-projects", kwargs={"workspace_id": ws.id}),
            {
                "name": "Q3 Launch",
                "key": "Q3L",
                "description": "Main product release",
                "status": Project.Status.ACTIVE,
                "priority": Project.Priority.HIGH,
                "start_date": "2026-09-01",
                "deadline": "2026-09-30",
            },
            format="json",
        )
        assert create_resp.status_code == 201
        project_data = create_resp.json()
        project_id = project_data["id"]
        assert project_data["key"] == "Q3L"
        assert project_data["member_count"] == 1

        # Cross-tenant isolation: outsider receives 404 on every project endpoint
        api_client.force_authenticate(user=outsider)
        for url in [
            reverse("workspace-projects", kwargs={"workspace_id": ws.id}),
            reverse("project-detail", kwargs={"project_id": project_id}),
            reverse("project-members", kwargs={"project_id": project_id}),
            reverse("project-activity", kwargs={"project_id": project_id}),
        ]:
            assert api_client.get(url).status_code == 404

        # Filter & search
        api_client.force_authenticate(user=owner)
        list_resp = api_client.get(
            reverse("workspace-projects", kwargs={"workspace_id": ws.id}),
            {"priority": "high", "search": "Q3L"},
        )
        assert list_resp.status_code == 200
        assert list_resp.json()["count"] == 1

        # Update progress & status
        patch_resp = api_client.patch(
            reverse("project-detail", kwargs={"project_id": project_id}),
            {"progress": 45, "status": Project.Status.ON_HOLD},
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["progress"] == 45
        assert patch_resp.json()["status"] == Project.Status.ON_HOLD

        # Archive blocks further edits until restored
        assert (
            api_client.post(
                reverse("project-archive", kwargs={"project_id": project_id})
            ).status_code
            == 200
        )
        assert (
            api_client.patch(
                reverse("project-detail", kwargs={"project_id": project_id}),
                {"progress": 50},
                format="json",
            ).status_code
            == 400
        )
        assert (
            api_client.post(
                reverse("project-unarchive", kwargs={"project_id": project_id})
            ).status_code
            == 200
        )

        # Delete requires exact confirm_name
        assert (
            api_client.delete(
                reverse("project-detail", kwargs={"project_id": project_id}),
                {"confirm_name": "Wrong"},
                format="json",
            ).status_code
            == 400
        )
        assert (
            api_client.delete(
                reverse("project-detail", kwargs={"project_id": project_id}),
                {"confirm_name": "Q3 Launch"},
                format="json",
            ).status_code
            == 204
        )
        assert not Project.objects.filter(id=project_id).exists()


@pytest.mark.django_db
class TestProjectRBACAndMembers:
    def test_rbac_and_cross_tenant_member_injection_blocked(self, api_client):
        owner = UserFactory(email="pm_owner@example.com")
        pm = UserFactory(email="pm_lead@example.com")
        member = UserFactory(email="pm_member@example.com")
        other_tenant_user = UserFactory(email="other_tenant@example.com")

        ws = WorkspaceFactory(name="Team Alpha", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=pm, role=WorkspaceMember.Role.PROJECT_MANAGER)
        WorkspaceMemberFactory(workspace=ws, user=member, role=WorkspaceMember.Role.MEMBER)

        # Member cannot create projects
        api_client.force_authenticate(user=member)
        assert (
            api_client.post(
                reverse("workspace-projects", kwargs={"workspace_id": ws.id}),
                {"name": "Unauthorized Project"},
                format="json",
            ).status_code
            == 403
        )

        # Project Manager can create project and add workspace member
        api_client.force_authenticate(user=pm)
        create_resp = api_client.post(
            reverse("workspace-projects", kwargs={"workspace_id": ws.id}),
            {"name": "Mobile App", "key": "MOB"},
            format="json",
        )
        assert create_resp.status_code == 201
        project_id = create_resp.json()["id"]

        # Cross-tenant user injection is blocked (400)
        bad_add = api_client.post(
            reverse("project-members", kwargs={"project_id": project_id}),
            {"user_id": str(other_tenant_user.id), "role": ProjectMember.Role.CONTRIBUTOR},
            format="json",
        )
        assert bad_add.status_code == 400

        # Valid workspace member can be added & removed
        add_resp = api_client.post(
            reverse("project-members", kwargs={"project_id": project_id}),
            {"user_id": str(member.id), "role": ProjectMember.Role.CONTRIBUTOR},
            format="json",
        )
        assert add_resp.status_code == 201
        pm_member_id = add_resp.json()["id"]

        pm_row = ProjectMember.objects.get(project_id=project_id, user=pm)

        # Regular member can view project & activity, but cannot edit or remove other members
        api_client.force_authenticate(user=member)
        assert (
            api_client.get(reverse("project-detail", kwargs={"project_id": project_id})).status_code
            == 200
        )
        assert (
            api_client.patch(
                reverse("project-detail", kwargs={"project_id": project_id}),
                {"name": "Renamed"},
                format="json",
            ).status_code
            == 403
        )
        assert (
            api_client.delete(
                reverse(
                    "project-member-remove",
                    kwargs={"project_id": project_id, "member_id": pm_row.id},
                )
            ).status_code
            == 403
        )

        # Project Manager CANNOT delete project (Owner/Admin only)
        api_client.force_authenticate(user=pm)
        assert (
            api_client.delete(
                reverse("project-detail", kwargs={"project_id": project_id}),
                {"confirm_name": "Mobile App"},
                format="json",
            ).status_code
            == 403
        )

        # Project Manager CAN remove project member and read activity feed
        assert (
            api_client.delete(
                reverse(
                    "project-member-remove",
                    kwargs={"project_id": project_id, "member_id": pm_member_id},
                )
            ).status_code
            == 204
        )
        act_resp = api_client.get(reverse("project-activity", kwargs={"project_id": project_id}))
        assert act_resp.status_code == 200
        actions = [item["action"] for item in act_resp.json()["results"]]
        assert "project.created" in actions
        assert "project.member_added" in actions
        assert "project.member_removed" in actions

    def test_duplicate_key_rejected_within_same_workspace(self, api_client):
        owner = UserFactory(email="key_owner@example.com")
        ws = WorkspaceFactory(name="Keys Co", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        ProjectFactory(workspace=ws, name="Existing", key="CORE", created_by=owner)

        api_client.force_authenticate(user=owner)
        resp = api_client.post(
            reverse("workspace-projects", kwargs={"workspace_id": ws.id}),
            {"name": "Another", "key": "CORE"},
            format="json",
        )
        assert resp.status_code == 400
