from django.urls import path

from apps.projects.views import WorkspaceProjectListCreateView
from apps.tasks.views import WorkspaceLabelDeleteView, WorkspaceLabelListCreateView

from .views import (
    AcceptInvitationView,
    MyPendingInvitationsView,
    RejectInvitationView,
    WorkspaceActivityListView,
    WorkspaceArchiveView,
    WorkspaceDetailView,
    WorkspaceInvitationListCreateView,
    WorkspaceInvitationRevokeView,
    WorkspaceListCreateView,
    WorkspaceLogoUploadView,
    WorkspaceMemberDetailView,
    WorkspaceMemberListView,
    WorkspaceOwnershipTransferView,
    WorkspaceUnarchiveView,
)

urlpatterns = [
    path("", WorkspaceListCreateView.as_view(), name="workspace-list-create"),
    path("invitations/mine/", MyPendingInvitationsView.as_view(), name="workspace-my-invitations"),
    path("invitations/accept/", AcceptInvitationView.as_view(), name="workspace-invitation-accept"),
    path("invitations/reject/", RejectInvitationView.as_view(), name="workspace-invitation-reject"),
    path("<uuid:workspace_id>/", WorkspaceDetailView.as_view(), name="workspace-detail"),
    path("<uuid:workspace_id>/archive/", WorkspaceArchiveView.as_view(), name="workspace-archive"),
    path(
        "<uuid:workspace_id>/unarchive/",
        WorkspaceUnarchiveView.as_view(),
        name="workspace-unarchive",
    ),
    path(
        "<uuid:workspace_id>/transfer-ownership/",
        WorkspaceOwnershipTransferView.as_view(),
        name="workspace-transfer-ownership",
    ),
    path(
        "<uuid:workspace_id>/logo/",
        WorkspaceLogoUploadView.as_view(),
        name="workspace-logo",
    ),
    path(
        "<uuid:workspace_id>/members/",
        WorkspaceMemberListView.as_view(),
        name="workspace-members",
    ),
    path(
        "<uuid:workspace_id>/members/<uuid:member_id>/",
        WorkspaceMemberDetailView.as_view(),
        name="workspace-member-detail",
    ),
    path(
        "<uuid:workspace_id>/invitations/",
        WorkspaceInvitationListCreateView.as_view(),
        name="workspace-invitations",
    ),
    path(
        "<uuid:workspace_id>/invitations/<uuid:invitation_id>/",
        WorkspaceInvitationRevokeView.as_view(),
        name="workspace-invitation-revoke",
    ),
    path(
        "<uuid:workspace_id>/activity/",
        WorkspaceActivityListView.as_view(),
        name="workspace-activity",
    ),
    path(
        "<uuid:workspace_id>/projects/",
        WorkspaceProjectListCreateView.as_view(),
        name="workspace-projects",
    ),
    path(
        "<uuid:workspace_id>/labels/",
        WorkspaceLabelListCreateView.as_view(),
        name="workspace-labels",
    ),
    path(
        "<uuid:workspace_id>/labels/<uuid:label_id>/",
        WorkspaceLabelDeleteView.as_view(),
        name="workspace-label-delete",
    ),
]
