from urllib.parse import parse_qs, urlparse

import pytest
from django.core import mail
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.workspaces.models import Workspace, WorkspaceInvitation, WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


def _extract_token(body: str) -> str:
    for word in body.split():
        if "token=" in word:
            return parse_qs(urlparse(word).query)["token"][0]
    raise AssertionError("No token found in email body.")


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestWorkspaceCRUDAndIsolation:
    def test_create_list_and_tenant_isolation(self, api_client):
        owner_a = UserFactory(email="ownera@example.com")
        owner_b = UserFactory(email="ownerb@example.com")

        api_client.force_authenticate(user=owner_a)
        create_resp = api_client.post(
            reverse("workspace-list-create"),
            {"name": "Acme Engineering", "description": "Core team"},
            format="json",
        )
        assert create_resp.status_code == 201
        ws_data = create_resp.json()
        assert ws_data["name"] == "Acme Engineering"
        assert ws_data["current_user_role"] == WorkspaceMember.Role.OWNER
        assert ws_data["member_count"] == 1
        ws_id = ws_data["id"]

        # Owner B cannot see Owner A's workspace in list or via direct ID (IDOR protection)
        api_client.force_authenticate(user=owner_b)
        list_resp = api_client.get(reverse("workspace-list-create"))
        assert list_resp.status_code == 200
        assert list_resp.json()["count"] == 0

        for url in [
            reverse("workspace-detail", kwargs={"workspace_id": ws_id}),
            reverse("workspace-members", kwargs={"workspace_id": ws_id}),
            reverse("workspace-invitations", kwargs={"workspace_id": ws_id}),
            reverse("workspace-activity", kwargs={"workspace_id": ws_id}),
        ]:
            assert api_client.get(url).status_code == 404

    def test_update_archive_unarchive_and_delete_safeguards(self, api_client):
        owner = UserFactory(email="owner@example.com")
        ws = WorkspaceFactory(name="Alpha Team", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)

        api_client.force_authenticate(user=owner)

        # Update name and settings
        patch_resp = api_client.patch(
            reverse("workspace-detail", kwargs={"workspace_id": ws.id}),
            {
                "name": "Alpha Core",
                "settings": {"timezone": "UTC", "allow_guest_comments": False},
            },
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["name"] == "Alpha Core"
        assert patch_resp.json()["settings"]["allow_guest_comments"] is False

        # Archive workspace -> blocks further edits
        arch_resp = api_client.post(reverse("workspace-archive", kwargs={"workspace_id": ws.id}))
        assert arch_resp.status_code == 200
        assert arch_resp.json()["is_archived"] is True

        blocked_edit = api_client.patch(
            reverse("workspace-detail", kwargs={"workspace_id": ws.id}),
            {"name": "Should Fail"},
            format="json",
        )
        assert blocked_edit.status_code == 400

        # Unarchive restores editing
        unarch_resp = api_client.post(
            reverse("workspace-unarchive", kwargs={"workspace_id": ws.id})
        )
        assert unarch_resp.status_code == 200
        assert unarch_resp.json()["is_archived"] is False

        # Delete safeguard rejects wrong confirm_name
        bad_del = api_client.delete(
            reverse("workspace-detail", kwargs={"workspace_id": ws.id}),
            {"confirm_name": "Wrong Name"},
            format="json",
        )
        assert bad_del.status_code == 400
        assert Workspace.objects.filter(id=ws.id).exists()

        # Delete succeeds with exact confirm_name
        ok_del = api_client.delete(
            reverse("workspace-detail", kwargs={"workspace_id": ws.id}),
            {"confirm_name": "Alpha Core"},
            format="json",
        )
        assert ok_del.status_code == 204
        assert not Workspace.objects.filter(id=ws.id).exists()


@pytest.mark.django_db
class TestWorkspaceRBACAndSafeguards:
    def test_role_based_access_control(self, api_client):
        owner = UserFactory(email="r_owner@example.com")
        admin = UserFactory(email="r_admin@example.com")
        member = UserFactory(email="r_member@example.com")
        guest = UserFactory(email="r_guest@example.com")

        ws = WorkspaceFactory(name="RBAC Corp", created_by=owner)
        owner_m = WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=admin, role=WorkspaceMember.Role.ADMIN)
        member_m = WorkspaceMemberFactory(
            workspace=ws, user=member, role=WorkspaceMember.Role.MEMBER
        )
        WorkspaceMemberFactory(workspace=ws, user=guest, role=WorkspaceMember.Role.GUEST)

        # Member & Guest cannot update settings, archive, or invite
        for low_user in (member, guest):
            api_client.force_authenticate(user=low_user)
            assert (
                api_client.patch(
                    reverse("workspace-detail", kwargs={"workspace_id": ws.id}),
                    {"name": "Hacked"},
                    format="json",
                ).status_code
                == 403
            )
            assert (
                api_client.post(
                    reverse("workspace-invitations", kwargs={"workspace_id": ws.id}),
                    {"email": "x@example.com", "role": "member"},
                    format="json",
                ).status_code
                == 403
            )

        # Admin can update settings and promote member -> project_manager
        api_client.force_authenticate(user=admin)
        assert (
            api_client.patch(
                reverse(
                    "workspace-member-detail",
                    kwargs={"workspace_id": ws.id, "member_id": member_m.id},
                ),
                {"role": WorkspaceMember.Role.PROJECT_MANAGER},
                format="json",
            ).status_code
            == 200
        )

        # Admin CANNOT promote to Owner, demote Owner, remove Owner, or delete workspace
        assert (
            api_client.patch(
                reverse(
                    "workspace-member-detail",
                    kwargs={"workspace_id": ws.id, "member_id": member_m.id},
                ),
                {"role": WorkspaceMember.Role.OWNER},
                format="json",
            ).status_code
            == 403
        )
        assert (
            api_client.delete(
                reverse(
                    "workspace-member-detail",
                    kwargs={"workspace_id": ws.id, "member_id": owner_m.id},
                ),
            ).status_code
            == 403
        )
        assert (
            api_client.delete(
                reverse("workspace-detail", kwargs={"workspace_id": ws.id}),
                {"confirm_name": "RBAC Corp"},
                format="json",
            ).status_code
            == 403
        )

        # Sole Owner cannot demote or remove themselves
        api_client.force_authenticate(user=owner)
        assert (
            api_client.patch(
                reverse(
                    "workspace-member-detail",
                    kwargs={"workspace_id": ws.id, "member_id": owner_m.id},
                ),
                {"role": WorkspaceMember.Role.ADMIN},
                format="json",
            ).status_code
            == 400
        )
        assert (
            api_client.delete(
                reverse(
                    "workspace-member-detail",
                    kwargs={"workspace_id": ws.id, "member_id": owner_m.id},
                ),
            ).status_code
            == 400
        )

        # Regular member CAN leave workspace on their own
        api_client.force_authenticate(user=member)
        assert (
            api_client.delete(
                reverse(
                    "workspace-member-detail",
                    kwargs={"workspace_id": ws.id, "member_id": member_m.id},
                ),
            ).status_code
            == 204
        )


@pytest.mark.django_db(transaction=True)
class TestWorkspaceInvitationsAndActivity:
    def test_invite_accept_wrong_user_blocked_and_activity_feed(self, api_client):
        owner = UserFactory(email="inv_owner@example.com")
        invitee = UserFactory(email="invitee@example.com")
        stranger = UserFactory(email="stranger@example.com")

        ws = WorkspaceFactory(name="Invite Lab", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)

        api_client.force_authenticate(user=owner)
        inv_resp = api_client.post(
            reverse("workspace-invitations", kwargs={"workspace_id": ws.id}),
            {"email": "Invitee@Example.com", "role": WorkspaceMember.Role.PROJECT_MANAGER},
            format="json",
        )
        assert inv_resp.status_code == 201
        assert len(mail.outbox) == 1
        raw_token = _extract_token(mail.outbox[0].body)

        # Stranger cannot hijack invitee's token
        api_client.force_authenticate(user=stranger)
        hijack_resp = api_client.post(
            reverse("workspace-invitation-accept"),
            {"token": raw_token},
            format="json",
        )
        assert hijack_resp.status_code == 403

        # Invitee sees pending invite in /invitations/mine/ and accepts via token
        api_client.force_authenticate(user=invitee)
        mine_resp = api_client.get(reverse("workspace-my-invitations"))
        assert mine_resp.status_code == 200
        assert mine_resp.json()["count"] == 1

        accept_resp = api_client.post(
            reverse("workspace-invitation-accept"),
            {"token": raw_token},
            format="json",
        )
        assert accept_resp.status_code == 200
        assert accept_resp.json()["role"] == WorkspaceMember.Role.PROJECT_MANAGER

        # Activity feed contains invitation & acceptance events
        act_resp = api_client.get(reverse("workspace-activity", kwargs={"workspace_id": ws.id}))
        assert act_resp.status_code == 200
        actions = [item["action"] for item in act_resp.json()["results"]]
        assert "workspace.member_invited" in actions
        assert "workspace.invitation_accepted" in actions

    def test_reject_and_revoke_invitation(self, api_client):
        owner = UserFactory(email="rev_owner@example.com")
        target = UserFactory(email="target@example.com")
        ws = WorkspaceFactory(name="Revoke Co", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)

        api_client.force_authenticate(user=owner)
        inv1 = api_client.post(
            reverse("workspace-invitations", kwargs={"workspace_id": ws.id}),
            {"email": "target@example.com", "role": WorkspaceMember.Role.MEMBER},
            format="json",
        ).json()

        # Target rejects using invitation_id
        api_client.force_authenticate(user=target)
        rej = api_client.post(
            reverse("workspace-invitation-reject"),
            {"invitation_id": inv1["id"]},
            format="json",
        )
        assert rej.status_code == 200
        assert rej.json()["status"] == WorkspaceInvitation.Status.REJECTED

        # Owner re-invites and then revokes
        api_client.force_authenticate(user=owner)
        inv2 = api_client.post(
            reverse("workspace-invitations", kwargs={"workspace_id": ws.id}),
            {"email": "target@example.com", "role": WorkspaceMember.Role.MEMBER},
            format="json",
        ).json()
        rev = api_client.delete(
            reverse(
                "workspace-invitation-revoke",
                kwargs={"workspace_id": ws.id, "invitation_id": inv2["id"]},
            )
        )
        assert rev.status_code == 204
        assert (
            WorkspaceInvitation.objects.get(id=inv2["id"]).status
            == WorkspaceInvitation.Status.REVOKED
        )

    def test_ownership_transfer_and_admin_creation_policy(self, api_client):
        owner = UserFactory(email="tr_owner@example.com")
        admin = UserFactory(email="tr_admin@example.com")
        member = UserFactory(email="tr_member@example.com")
        ws = WorkspaceFactory(name="Gov Corp", created_by=owner)
        owner_m = WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        admin_m = WorkspaceMemberFactory(workspace=ws, user=admin, role=WorkspaceMember.Role.ADMIN)
        member_m = WorkspaceMemberFactory(
            workspace=ws, user=member, role=WorkspaceMember.Role.MEMBER
        )

        # Admin cannot promote member to Admin when allow_admins_create_admins is False (default)
        api_client.force_authenticate(user=admin)
        assert (
            api_client.patch(
                reverse(
                    "workspace-member-detail",
                    kwargs={"workspace_id": ws.id, "member_id": member_m.id},
                ),
                {"role": WorkspaceMember.Role.ADMIN},
                format="json",
            ).status_code
            == 403
        )
        # Admin cannot transfer ownership
        assert (
            api_client.post(
                reverse("workspace-transfer-ownership", kwargs={"workspace_id": ws.id}),
                {"member_id": str(member_m.id), "confirm_name": "Gov Corp"},
                format="json",
            ).status_code
            == 403
        )

        # Owner transfer fails with wrong confirm_name
        api_client.force_authenticate(user=owner)
        assert (
            api_client.post(
                reverse("workspace-transfer-ownership", kwargs={"workspace_id": ws.id}),
                {"member_id": str(admin_m.id), "confirm_name": "Wrong"},
                format="json",
            ).status_code
            == 400
        )

        # Owner transfer succeeds with exact confirm_name -> swaps roles cleanly
        ok = api_client.post(
            reverse("workspace-transfer-ownership", kwargs={"workspace_id": ws.id}),
            {"member_id": str(admin_m.id), "confirm_name": "Gov Corp"},
            format="json",
        )
        assert ok.status_code == 200
        assert ok.json()["role"] == WorkspaceMember.Role.OWNER
        owner_m.refresh_from_db()
        assert owner_m.role == WorkspaceMember.Role.ADMIN
