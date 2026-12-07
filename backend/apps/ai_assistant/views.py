from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projects.permissions import IsProjectWorkspaceMember
from apps.projects.selectors import list_workspace_projects
from apps.tasks.serializers import TaskSerializer
from apps.workspaces.permissions import CONTRIBUTOR_ROLES, HasWorkspaceRole, IsWorkspaceMember

from . import services
from .models import AIGeneration
from .serializers import (
    AIGenerationSerializer,
    ApplyGeneratedTasksRequestSerializer,
    GenerateDescriptionRequestSerializer,
    GenerateTasksRequestSerializer,
)


def _paginate(queryset, request, serializer_class):
    paginator = PageNumberPagination()
    page = paginator.paginate_queryset(queryset, request)
    serializer = serializer_class(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)


class BaseProjectAIView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember]
    throttle_scope = "ai_assistant"


class ProjectGenerateTasksView(BaseProjectAIView):
    @extend_schema(
        tags=["ai_assistant"],
        summary="Generate suggested tasks from a project description (review before saving)",
        request=GenerateTasksRequestSerializer,
        responses={200: AIGenerationSerializer},
    )
    def post(self, request, project_id):
        serializer = GenerateTasksRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        gen = services.generate_tasks_from_description(
            project=request.project,
            membership=request.workspace_membership,
            user=request.user,
            description=serializer.validated_data.get("description", ""),
            max_tasks=serializer.validated_data.get("max_tasks", 6),
            request=request,
        )
        return Response(AIGenerationSerializer(gen).data, status=status.HTTP_200_OK)


class ProjectApplyGeneratedTasksView(BaseProjectAIView):
    @extend_schema(
        tags=["ai_assistant"],
        summary="Create user-reviewed AI-generated tasks in the project",
        request=ApplyGeneratedTasksRequestSerializer,
        responses={201: TaskSerializer(many=True)},
    )
    def post(self, request, project_id):
        serializer = ApplyGeneratedTasksRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created = services.apply_generated_tasks(
            project=request.project,
            membership=request.workspace_membership,
            user=request.user,
            tasks_payload=serializer.validated_data["tasks"],
            request=request,
        )
        return Response(
            TaskSerializer(created, many=True, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectSuggestPrioritiesView(BaseProjectAIView):
    @extend_schema(
        tags=["ai_assistant"],
        summary="Suggest priorities for open tasks in the project",
        request=None,
        responses={200: AIGenerationSerializer},
    )
    def post(self, request, project_id):
        gen = services.suggest_task_priorities(
            project=request.project,
            membership=request.workspace_membership,
            user=request.user,
            request=request,
        )
        return Response(AIGenerationSerializer(gen).data, status=status.HTTP_200_OK)


class ProjectGenerateDescriptionView(BaseProjectAIView):
    @extend_schema(
        tags=["ai_assistant"],
        summary="Generate a structured task description",
        request=GenerateDescriptionRequestSerializer,
        responses={200: AIGenerationSerializer},
    )
    def post(self, request, project_id):
        serializer = GenerateDescriptionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        gen = services.generate_task_description(
            project=request.project,
            membership=request.workspace_membership,
            user=request.user,
            title=serializer.validated_data["title"],
            context=serializer.validated_data.get("context", ""),
            request=request,
        )
        return Response(AIGenerationSerializer(gen).data, status=status.HTTP_200_OK)


class ProjectSummarizeProgressView(BaseProjectAIView):
    @extend_schema(
        tags=["ai_assistant"],
        summary="Summarize current project progress and highlights",
        request=None,
        responses={200: AIGenerationSerializer},
    )
    def post(self, request, project_id):
        gen = services.summarize_project_progress(
            project=request.project,
            membership=request.workspace_membership,
            user=request.user,
            request=request,
        )
        return Response(AIGenerationSerializer(gen).data, status=status.HTTP_200_OK)


class ProjectDeadlineRisksView(BaseProjectAIView):
    @extend_schema(
        tags=["ai_assistant"],
        summary="Identify deadline, blocker, dependency, and workload risks",
        request=None,
        responses={200: AIGenerationSerializer},
    )
    def post(self, request, project_id):
        gen = services.identify_deadline_risks(
            project=request.project,
            membership=request.workspace_membership,
            user=request.user,
            request=request,
        )
        return Response(AIGenerationSerializer(gen).data, status=status.HTTP_200_OK)


class ProjectWeeklyReportView(BaseProjectAIView):
    @extend_schema(
        tags=["ai_assistant"],
        summary="Generate a weekly project status report",
        request=None,
        responses={200: AIGenerationSerializer},
    )
    def post(self, request, project_id):
        gen = services.generate_weekly_report(
            project=request.project,
            membership=request.workspace_membership,
            user=request.user,
            request=request,
        )
        return Response(AIGenerationSerializer(gen).data, status=status.HTTP_200_OK)


class ProjectAIHistoryView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember]

    @extend_schema(
        tags=["ai_assistant"],
        summary="List AI generation history for a project",
        responses={200: AIGenerationSerializer(many=True)},
    )
    def get(self, request, project_id):
        qs = AIGeneration.objects.filter(project=request.project).select_related("project", "user")
        return _paginate(qs, request, AIGenerationSerializer)


class WorkspaceAIHistoryView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = CONTRIBUTOR_ROLES

    @extend_schema(
        tags=["ai_assistant"],
        summary="List AI generation history across accessible workspace projects",
        responses={200: AIGenerationSerializer(many=True)},
    )
    def get(self, request, workspace_id):
        accessible_project_ids = list_workspace_projects(
            workspace=request.workspace,
            membership=request.workspace_membership,
            include_archived=True,
        ).values_list("id", flat=True)
        qs = AIGeneration.objects.filter(
            workspace=request.workspace,
            project_id__in=accessible_project_ids,
        ).select_related("project", "user")
        return _paginate(qs, request, AIGenerationSerializer)
