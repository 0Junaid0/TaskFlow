from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.workspaces.permissions import (
    ALL_ROLES,
    MANAGER_ROLES,
    HasWorkspaceRole,
    IsWorkspaceMember,
)

from . import selectors, services
from .models import ProjectMember
from .permissions import HasProjectAccess, IsProjectWorkspaceMember
from .serializers import (
    ProjectActivitySerializer,
    ProjectCreateSerializer,
    ProjectDeleteSerializer,
    ProjectMemberAddSerializer,
    ProjectMemberSerializer,
    ProjectSerializer,
    ProjectUpdateSerializer,
)


def _paginate(queryset, request, serializer_class):
    paginator = PageNumberPagination()
    page = paginator.paginate_queryset(queryset, request)
    serializer = serializer_class(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)


class WorkspaceProjectListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles_by_method = {
        "GET": ALL_ROLES,
        "POST": MANAGER_ROLES,
    }

    @extend_schema(
        tags=["projects"],
        summary="List projects in a workspace",
        responses={200: ProjectSerializer(many=True)},
    )
    def get(self, request, workspace_id):
        include_archived = request.query_params.get("include_archived", "false").lower() in (
            "true",
            "1",
            "yes",
        )
        qs = selectors.list_workspace_projects(
            workspace=request.workspace,
            status=request.query_params.get("status"),
            priority=request.query_params.get("priority"),
            search=request.query_params.get("search"),
            ordering=request.query_params.get("ordering"),
            include_archived=include_archived,
        )
        return _paginate(qs, request, ProjectSerializer)

    @extend_schema(
        tags=["projects"],
        summary="Create a project in a workspace",
        request=ProjectCreateSerializer,
        responses={201: ProjectSerializer},
    )
    def post(self, request, workspace_id):
        serializer = ProjectCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = services.create_project(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            request=request,
            **serializer.validated_data,
        )
        loaded = selectors.get_project_by_id(project_id=project.id)
        return Response(
            ProjectSerializer(loaded, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember, HasProjectAccess]
    is_project_delete = True

    @extend_schema(
        tags=["projects"],
        summary="Retrieve project overview",
        responses={200: ProjectSerializer},
    )
    def get(self, request, project_id):
        return Response(ProjectSerializer(request.project, context={"request": request}).data)

    @extend_schema(
        tags=["projects"],
        summary="Update project details",
        request=ProjectUpdateSerializer,
        responses={200: ProjectSerializer},
    )
    def patch(self, request, project_id):
        serializer = ProjectUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_project(
            project=request.project,
            actor_membership=request.workspace_membership,
            data=serializer.validated_data,
            request=request,
        )
        loaded = selectors.get_project_by_id(project_id=project_id)
        return Response(ProjectSerializer(loaded, context={"request": request}).data)

    @extend_schema(
        tags=["projects"],
        summary="Delete project (Owner/Admin only, requires confirm_name)",
        request=ProjectDeleteSerializer,
        responses={204: None},
    )
    def delete(self, request, project_id):
        serializer = ProjectDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.delete_project(
            project=request.project,
            actor_membership=request.workspace_membership,
            confirm_name=serializer.validated_data["confirm_name"],
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectArchiveView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember, HasProjectAccess]

    @extend_schema(
        tags=["projects"],
        summary="Archive a project",
        request=None,
        responses={200: ProjectSerializer},
    )
    def post(self, request, project_id):
        services.set_project_archived(
            project=request.project,
            actor_membership=request.workspace_membership,
            archived=True,
            request=request,
        )
        loaded = selectors.get_project_by_id(project_id=project_id)
        return Response(ProjectSerializer(loaded, context={"request": request}).data)


class ProjectUnarchiveView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember, HasProjectAccess]

    @extend_schema(
        tags=["projects"],
        summary="Restore an archived project",
        request=None,
        responses={200: ProjectSerializer},
    )
    def post(self, request, project_id):
        services.set_project_archived(
            project=request.project,
            actor_membership=request.workspace_membership,
            archived=False,
            request=request,
        )
        loaded = selectors.get_project_by_id(project_id=project_id)
        return Response(ProjectSerializer(loaded, context={"request": request}).data)


class ProjectMemberListAddView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember, HasProjectAccess]

    @extend_schema(
        tags=["projects"],
        summary="List project members",
        responses={200: ProjectMemberSerializer(many=True)},
    )
    def get(self, request, project_id):
        qs = selectors.list_project_members(project=request.project)
        return _paginate(qs, request, ProjectMemberSerializer)

    @extend_schema(
        tags=["projects"],
        summary="Add a workspace member to the project",
        request=ProjectMemberAddSerializer,
        responses={201: ProjectMemberSerializer},
    )
    def post(self, request, project_id):
        serializer = ProjectMemberAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = services.add_project_member(
            project=request.project,
            actor_membership=request.workspace_membership,
            user_id=serializer.validated_data["user_id"],
            role=serializer.validated_data["role"],
            request=request,
        )
        return Response(
            ProjectMemberSerializer(member, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectMemberRemoveView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember, HasProjectAccess]

    @extend_schema(
        tags=["projects"],
        summary="Remove a member from the project",
        responses={204: None},
    )
    def delete(self, request, project_id, member_id):
        target = get_object_or_404(
            ProjectMember.objects.select_related("user"),
            id=member_id,
            project=request.project,
        )
        services.remove_project_member(
            project=request.project,
            target_member=target,
            actor_membership=request.workspace_membership,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectActivityListView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember]

    @extend_schema(
        tags=["projects"],
        summary="List project activity history",
        responses={200: ProjectActivitySerializer(many=True)},
    )
    def get(self, request, project_id):
        qs = selectors.list_project_activity(project=request.project)
        return _paginate(qs, request, ProjectActivitySerializer)
