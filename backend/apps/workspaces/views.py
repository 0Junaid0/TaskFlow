from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import selectors, services
from .models import WorkspaceInvitation, WorkspaceMember
from .permissions import ADMIN_ROLES, ALL_ROLES, HasWorkspaceRole, IsWorkspaceMember
from .serializers import (
    WorkspaceActivitySerializer,
    WorkspaceCreateSerializer,
    WorkspaceDeleteSerializer,
    WorkspaceInvitationActionSerializer,
    WorkspaceInvitationCreateSerializer,
    WorkspaceInvitationSerializer,
    WorkspaceLogoUploadSerializer,
    WorkspaceMemberRoleUpdateSerializer,
    WorkspaceMemberSerializer,
    WorkspaceOwnershipTransferSerializer,
    WorkspaceSerializer,
    WorkspaceUpdateSerializer,
)


def _paginate_queryset(queryset, request, serializer_class, context=None):
    paginator = PageNumberPagination()
    page = paginator.paginate_queryset(queryset, request)
    serializer = serializer_class(page, many=True, context=context or {"request": request})
    return paginator.get_paginated_response(serializer.data)


class WorkspaceListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["workspaces"],
        summary="List workspaces the authenticated user belongs to",
        responses={200: WorkspaceSerializer(many=True)},
    )
    def get(self, request):
        archived_param = request.query_params.get("is_archived")
        is_archived = None
        if archived_param is not None:
            is_archived = archived_param.lower() in ("true", "1", "yes")
        search = request.query_params.get("search")
        qs = selectors.list_user_workspaces(
            user=request.user,
            is_archived=is_archived,
            search=search,
        )
        return _paginate_queryset(qs, request, WorkspaceSerializer)

    @extend_schema(
        tags=["workspaces"],
        summary="Create a new workspace",
        request=WorkspaceCreateSerializer,
        responses={201: WorkspaceSerializer},
    )
    def post(self, request):
        serializer = WorkspaceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        workspace = services.create_workspace(
            user=request.user,
            name=serializer.validated_data["name"],
            description=serializer.validated_data.get("description", ""),
            workspace_settings=serializer.validated_data.get("settings"),
            request=request,
        )
        annotated = selectors.get_workspace_for_user(workspace_id=workspace.id, user=request.user)
        return Response(
            WorkspaceSerializer(annotated, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class WorkspaceDetailView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles_by_method = {
        "GET": ALL_ROLES,
        "PATCH": ADMIN_ROLES,
        "DELETE": {WorkspaceMember.Role.OWNER},
    }

    @extend_schema(
        tags=["workspaces"],
        summary="Retrieve workspace details",
        responses={200: WorkspaceSerializer},
    )
    def get(self, request, workspace_id):
        workspace = selectors.get_workspace_for_user(workspace_id=workspace_id, user=request.user)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)

    @extend_schema(
        tags=["workspaces"],
        summary="Update workspace metadata and settings",
        request=WorkspaceUpdateSerializer,
        responses={200: WorkspaceSerializer},
    )
    def patch(self, request, workspace_id):
        serializer = WorkspaceUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_workspace(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            data=serializer.validated_data,
            request=request,
        )
        workspace = selectors.get_workspace_for_user(workspace_id=workspace_id, user=request.user)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)

    @extend_schema(
        tags=["workspaces"],
        summary="Delete workspace (Owner only, requires confirm_name)",
        request=WorkspaceDeleteSerializer,
        responses={204: None},
    )
    def delete(self, request, workspace_id):
        serializer = WorkspaceDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.delete_workspace(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            confirm_name=serializer.validated_data["confirm_name"],
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceArchiveView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = ADMIN_ROLES

    @extend_schema(
        tags=["workspaces"],
        summary="Archive workspace",
        request=None,
        responses={200: WorkspaceSerializer},
    )
    def post(self, request, workspace_id):
        services.set_workspace_archived(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            archived=True,
            request=request,
        )
        workspace = selectors.get_workspace_for_user(workspace_id=workspace_id, user=request.user)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)


class WorkspaceUnarchiveView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = ADMIN_ROLES

    @extend_schema(
        tags=["workspaces"],
        summary="Restore an archived workspace",
        request=None,
        responses={200: WorkspaceSerializer},
    )
    def post(self, request, workspace_id):
        services.set_workspace_archived(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            archived=False,
            request=request,
        )
        workspace = selectors.get_workspace_for_user(workspace_id=workspace_id, user=request.user)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)


class WorkspaceMemberListView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember]

    @extend_schema(
        tags=["workspaces"],
        summary="List workspace members",
        responses={200: WorkspaceMemberSerializer(many=True)},
    )
    def get(self, request, workspace_id):
        qs = selectors.list_workspace_members(workspace=request.workspace)
        return _paginate_queryset(qs, request, WorkspaceMemberSerializer)


class WorkspaceMemberDetailView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles_by_method = {
        "PATCH": ADMIN_ROLES,
        "DELETE": ALL_ROLES,  # Self-leave allowed for all; removing others checked in service
    }

    @extend_schema(
        tags=["workspaces"],
        summary="Update workspace member role",
        request=WorkspaceMemberRoleUpdateSerializer,
        responses={200: WorkspaceMemberSerializer},
    )
    def patch(self, request, workspace_id, member_id):
        target = get_object_or_404(
            WorkspaceMember.objects.select_related("user", "user__profile"),
            id=member_id,
            workspace=request.workspace,
        )
        serializer = WorkspaceMemberRoleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = services.update_member_role(
            workspace=request.workspace,
            target_membership=target,
            actor_membership=request.workspace_membership,
            new_role=serializer.validated_data["role"],
            request=request,
        )
        return Response(WorkspaceMemberSerializer(updated, context={"request": request}).data)

    @extend_schema(
        tags=["workspaces"],
        summary="Remove a member from workspace (or leave workspace)",
        responses={204: None},
    )
    def delete(self, request, workspace_id, member_id):
        target = get_object_or_404(
            WorkspaceMember.objects.select_related("user"),
            id=member_id,
            workspace=request.workspace,
        )
        services.remove_member(
            workspace=request.workspace,
            target_membership=target,
            actor_membership=request.workspace_membership,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceInvitationListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = ADMIN_ROLES

    @extend_schema(
        tags=["workspaces"],
        summary="List workspace invitations",
        responses={200: WorkspaceInvitationSerializer(many=True)},
    )
    def get(self, request, workspace_id):
        inv_status = request.query_params.get("status")
        qs = selectors.list_workspace_invitations(workspace=request.workspace, status=inv_status)
        return _paginate_queryset(qs, request, WorkspaceInvitationSerializer)

    @extend_schema(
        tags=["workspaces"],
        summary="Invite a user to the workspace by email",
        request=WorkspaceInvitationCreateSerializer,
        responses={201: WorkspaceInvitationSerializer},
    )
    def post(self, request, workspace_id):
        serializer = WorkspaceInvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = services.invite_member(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            email=serializer.validated_data["email"],
            role=serializer.validated_data["role"],
            request=request,
        )
        return Response(
            WorkspaceInvitationSerializer(invitation, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class WorkspaceInvitationRevokeView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = ADMIN_ROLES

    @extend_schema(
        tags=["workspaces"],
        summary="Revoke a pending workspace invitation",
        responses={204: None},
    )
    def delete(self, request, workspace_id, invitation_id):
        invitation = get_object_or_404(
            WorkspaceInvitation,
            id=invitation_id,
            workspace=request.workspace,
        )
        services.revoke_invitation(
            workspace=request.workspace,
            invitation=invitation,
            actor_membership=request.workspace_membership,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyPendingInvitationsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["workspaces"],
        summary="List pending workspace invitations for the authenticated user",
        responses={200: WorkspaceInvitationSerializer(many=True)},
    )
    def get(self, request):
        qs = selectors.list_user_pending_invitations(user=request.user)
        return _paginate_queryset(qs, request, WorkspaceInvitationSerializer)


class AcceptInvitationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["workspaces"],
        summary="Accept a workspace invitation",
        request=WorkspaceInvitationActionSerializer,
        responses={200: WorkspaceMemberSerializer},
    )
    def post(self, request):
        serializer = WorkspaceInvitationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = services.accept_invitation(
            user=request.user,
            raw_token=serializer.validated_data.get("token"),
            invitation_id=serializer.validated_data.get("invitation_id"),
            request=request,
        )
        return Response(
            WorkspaceMemberSerializer(membership, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class RejectInvitationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["workspaces"],
        summary="Reject a workspace invitation",
        request=WorkspaceInvitationActionSerializer,
        responses={200: WorkspaceInvitationSerializer},
    )
    def post(self, request):
        serializer = WorkspaceInvitationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = services.reject_invitation(
            user=request.user,
            raw_token=serializer.validated_data.get("token"),
            invitation_id=serializer.validated_data.get("invitation_id"),
            request=request,
        )
        return Response(
            WorkspaceInvitationSerializer(invitation, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class WorkspaceActivityListView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember]

    @extend_schema(
        tags=["workspaces"],
        summary="List workspace activity history",
        responses={200: WorkspaceActivitySerializer(many=True)},
    )
    def get(self, request, workspace_id):
        qs = selectors.list_workspace_activity(workspace=request.workspace)
        return _paginate_queryset(qs, request, WorkspaceActivitySerializer)


class WorkspaceOwnershipTransferView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = {WorkspaceMember.Role.OWNER}

    @extend_schema(
        tags=["workspaces"],
        summary="Transfer workspace ownership to another member (Owner only)",
        request=WorkspaceOwnershipTransferSerializer,
        responses={200: WorkspaceMemberSerializer},
    )
    def post(self, request, workspace_id):
        serializer = WorkspaceOwnershipTransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = get_object_or_404(
            WorkspaceMember.objects.select_related("user", "user__profile"),
            id=serializer.validated_data["member_id"],
            workspace=request.workspace,
        )
        updated = services.transfer_ownership(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            target_membership=target,
            confirm_name=serializer.validated_data["confirm_name"],
            request=request,
        )
        return Response(WorkspaceMemberSerializer(updated, context={"request": request}).data)


class WorkspaceLogoUploadView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = ADMIN_ROLES
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        tags=["workspaces"],
        summary="Upload or replace workspace logo",
        request=WorkspaceLogoUploadSerializer,
        responses={200: WorkspaceSerializer},
    )
    def post(self, request, workspace_id):
        serializer = WorkspaceLogoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.update_workspace_logo(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            image_file=serializer.validated_data["logo"],
            request=request,
        )
        workspace = selectors.get_workspace_for_user(workspace_id=workspace_id, user=request.user)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)
