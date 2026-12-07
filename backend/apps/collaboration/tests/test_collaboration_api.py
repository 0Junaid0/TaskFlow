import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.notifications.models import Notification
from apps.projects.models import ProjectMember
from apps.projects.tests.factories import ProjectFactory, ProjectMemberFactory
from apps.tasks.tests.factories import TaskFactory
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.tests.factories import WorkspaceFactory, WorkspaceMemberFactory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db(transaction=True)
class TestCommentsMentionsAndNotifications:
    def test_comment_mentions_only_workspace_members_and_notifies(self, api_client):
        owner = UserFactory(email="c_owner@example.com")
        dev = UserFactory(email="c_dev@example.com")
        outsider = UserFactory(email="c_outsider@example.com")

        ws = WorkspaceFactory(name="Collab Co", created_by=owner)
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=dev, role=WorkspaceMember.Role.MEMBER)
        project = ProjectFactory(workspace=ws, name="App", key="APP", created_by=owner)
        task = TaskFactory(project=project, title="Fix auth", reporter=owner)

        api_client.force_authenticate(user=owner)
        resp = api_client.post(
            reverse("task-comments", kwargs={"task_id": task.id}),
            {"body": "Hey @c_dev@example.com please check this! Cc @c_outsider@example.com"},
            format="json",
        )
        assert resp.status_code == 201
        data = resp.json()
        # Outsider is NOT resolved as a mention
        assert [m["email"] for m in data["mentions"]] == ["c_dev@example.com"]
        comment_id = data["id"]

        # Dev received in-app notification & mention email
        assert Notification.objects.filter(
            recipient=dev, event_type=Notification.EventType.USER_MENTIONED
        ).exists()
        assert not Notification.objects.filter(recipient=outsider).exists()
        assert len(mail.outbox) == 1

        # Dev cannot edit owner's comment, owner can
        api_client.force_authenticate(user=dev)
        assert (
            api_client.patch(
                reverse("comment-detail", kwargs={"comment_id": comment_id}),
                {"body": "Tampered"},
                format="json",
            ).status_code
            == 403
        )

        # Dev checks unread count, marks all read, and updates preferences
        assert api_client.get(reverse("notification-unread-count")).json()["unread_count"] == 1
        assert api_client.post(reverse("notification-read-all")).json()["marked_read"] == 1
        assert api_client.get(reverse("notification-unread-count")).json()["unread_count"] == 0

        pref_resp = api_client.patch(
            reverse("notification-preferences"),
            {"email_enabled": False},
            format="json",
        )
        assert pref_resp.status_code == 200
        assert pref_resp.json()["email_enabled"] is False

        # Outsider gets 404 on task comments & comment detail
        api_client.force_authenticate(user=outsider)
        assert (
            api_client.get(reverse("task-comments", kwargs={"task_id": task.id})).status_code == 404
        )
        assert (
            api_client.delete(
                reverse("comment-detail", kwargs={"comment_id": comment_id})
            ).status_code
            == 404
        )

    def test_guest_comment_setting_and_attachments_validation(
        self, api_client, settings, tmp_path
    ):
        settings.MEDIA_ROOT = tmp_path
        owner = UserFactory(email="a_owner@example.com")
        guest = UserFactory(email="a_guest@example.com")
        ws = WorkspaceFactory(
            name="Files Co",
            created_by=owner,
            settings={"allow_guest_comments": False},
        )
        WorkspaceMemberFactory(workspace=ws, user=owner, role=WorkspaceMember.Role.OWNER)
        WorkspaceMemberFactory(workspace=ws, user=guest, role=WorkspaceMember.Role.GUEST)
        project = ProjectFactory(workspace=ws, name="Docs", key="DOC", created_by=owner)
        ProjectMemberFactory(
            project=project,
            user=guest,
            role=ProjectMember.Role.GUEST,
            can_comment=True,
            can_upload_attachments=False,
        )
        task = TaskFactory(project=project, title="Upload spec", reporter=owner)

        # Guest blocked from commenting when allow_guest_comments=False and from uploading
        api_client.force_authenticate(user=guest)
        assert (
            api_client.post(
                reverse("task-comments", kwargs={"task_id": task.id}),
                {"body": "Hello"},
                format="json",
            ).status_code
            == 403
        )
        guest_file = SimpleUploadedFile("notes.txt", b"hello", content_type="text/plain")
        assert (
            api_client.post(
                reverse("task-attachments", kwargs={"task_id": task.id}),
                {"file": guest_file},
                format="multipart",
            ).status_code
            == 403
        )

        # Owner uploads valid file and gets rejected on disallowed extension
        api_client.force_authenticate(user=owner)
        bad_file = SimpleUploadedFile("malware.exe", b"MZ", content_type="application/octet-stream")
        assert (
            api_client.post(
                reverse("task-attachments", kwargs={"task_id": task.id}),
                {"file": bad_file},
                format="multipart",
            ).status_code
            == 400
        )

        ok_file = SimpleUploadedFile("spec.txt", b"TaskFlow spec", content_type="text/plain")
        up_resp = api_client.post(
            reverse("task-attachments", kwargs={"task_id": task.id}),
            {"file": ok_file},
            format="multipart",
        )
        assert up_resp.status_code == 201
        att_id = up_resp.json()["id"]
        assert up_resp.json()["original_name"] == "spec.txt"

        assert (
            api_client.delete(
                reverse("attachment-delete", kwargs={"attachment_id": att_id})
            ).status_code
            == 204
        )
