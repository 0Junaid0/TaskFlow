from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projects.permissions import IsProjectWorkspaceMember
from apps.workspaces.permissions import (
    ALL_ROLES,
    CONTRIBUTOR_ROLES,
    HasWorkspaceRole,
    IsWorkspaceMember,
)

from . import selectors, services
from .models import Label, TaskDependency, TimeEntry
from .permissions import HasTaskAccess, IsTaskWorkspaceMember
from .serializers import (
    LabelCreateSerializer,
    LabelSerializer,
    TaskActivitySerializer,
    TaskBulkOperationSerializer,
    TaskCreateSerializer,
    TaskDependencyCreateSerializer,
    TaskDependencySerializer,
    TaskSerializer,
    TaskUpdateSerializer,
    TimeEntryCreateSerializer,
    TimeEntrySerializer,
)


def _paginate(queryset, request, serializer_class):
    paginator = PageNumberPagination()
    page = paginator.paginate_queryset(queryset, request)
    serializer = serializer_class(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)


class WorkspaceLabelListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles_by_method = {"GET": ALL_ROLES, "POST": CONTRIBUTOR_ROLES}

    @extend_schema(
        tags=["tasks"],
        summary="List workspace labels",
        responses={200: LabelSerializer(many=True)},
    )
    def get(self, request, workspace_id):
        qs = selectors.list_workspace_labels(workspace=request.workspace)
        return Response(LabelSerializer(qs, many=True).data)

    @extend_schema(
        tags=["tasks"],
        summary="Create a workspace label",
        request=LabelCreateSerializer,
        responses={201: LabelSerializer},
    )
    def post(self, request, workspace_id):
        serializer = LabelCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        label = services.create_label(
            workspace=request.workspace,
            actor_membership=request.workspace_membership,
            **serializer.validated_data,
        )
        return Response(LabelSerializer(label).data, status=status.HTTP_201_CREATED)


class WorkspaceLabelDeleteView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = CONTRIBUTOR_ROLES

    @extend_schema(tags=["tasks"], summary="Delete a workspace label", responses={204: None})
    def delete(self, request, workspace_id, label_id):
        label = get_object_or_404(Label, id=label_id, workspace=request.workspace)
        label.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectTaskListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember]

    @extend_schema(
        tags=["tasks"],
        summary="List and filter tasks in a project",
        responses={200: TaskSerializer(many=True)},
    )
    def get(self, request, project_id):
        params = request.query_params
        top_level_only = params.get("top_level_only", "false").lower() in ("true", "1", "yes")
        is_overdue_param = params.get("is_overdue")
        is_overdue = (
            is_overdue_param.lower() in ("true", "1", "yes") if is_overdue_param else None
        )
        qs = selectors.list_project_tasks(
            project=request.project,
            status=params.get("status"),
            priority=params.get("priority"),
            assignee_id=params.get("assignee"),
            label_id=params.get("label"),
            parent_task_id=params.get("parent_task"),
            top_level_only=top_level_only,
            due_before=params.get("due_before"),
            due_after=params.get("due_after"),
            is_overdue=is_overdue,
            search=params.get("search"),
            ordering=params.get("ordering"),
        )
        return _paginate(qs, request, TaskSerializer)

    @extend_schema(
        tags=["tasks"],
        summary="Create a task in a project",
        request=TaskCreateSerializer,
        responses={201: TaskSerializer},
    )
    def post(self, request, project_id):
        serializer = TaskCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = services.create_task(
            project=request.project,
            actor_membership=request.workspace_membership,
            actor_user=request.user,
            request=request,
            **serializer.validated_data,
        )
        loaded = selectors.get_task_by_id(task_id=task.id)
        return Response(
            TaskSerializer(loaded, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectTaskBulkView(APIView):
    permission_classes = [IsAuthenticated, IsProjectWorkspaceMember]

    @extend_schema(
        tags=["tasks"],
        summary="Bulk update or delete tasks in a project",
        request=TaskBulkOperationSerializer,
        responses={200: None},
    )
    def post(self, request, project_id):
        serializer = TaskBulkOperationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        count = services.bulk_operate_tasks(
            project=request.project,
            actor_membership=request.workspace_membership,
            request=request,
            **serializer.validated_data,
        )
        return Response({"affected": count}, status=status.HTTP_200_OK)


class TaskDetailView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember, HasTaskAccess]
    is_task_delete = True

    @extend_schema(tags=["tasks"], summary="Retrieve task detail", responses={200: TaskSerializer})
    def get(self, request, task_id):
        return Response(TaskSerializer(request.task, context={"request": request}).data)

    @extend_schema(
        tags=["tasks"],
        summary="Update task fields, assignees, or labels",
        request=TaskUpdateSerializer,
        responses={200: TaskSerializer},
    )
    def patch(self, request, task_id):
        serializer = TaskUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_task(
            task=request.task,
            actor_membership=request.workspace_membership,
            actor_user=request.user,
            data=serializer.validated_data,
            request=request,
        )
        loaded = selectors.get_task_by_id(task_id=task_id)
        return Response(TaskSerializer(loaded, context={"request": request}).data)

    @extend_schema(tags=["tasks"], summary="Delete task", responses={204: None})
    def delete(self, request, task_id):
        services.delete_task(
            task=request.task,
            actor_membership=request.workspace_membership,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskDuplicateView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember, HasTaskAccess]

    @extend_schema(
        tags=["tasks"],
        summary="Duplicate a task",
        request=None,
        responses={201: TaskSerializer},
    )
    def post(self, request, task_id):
        copy = services.duplicate_task(
            task=request.task,
            actor_membership=request.workspace_membership,
            request=request,
        )
        loaded = selectors.get_task_by_id(task_id=copy.id)
        return Response(
            TaskSerializer(loaded, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class TaskDependencyCreateView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember, HasTaskAccess]

    @extend_schema(
        tags=["tasks"],
        summary="Add a task dependency",
        request=TaskDependencyCreateSerializer,
        responses={201: TaskDependencySerializer},
    )
    def post(self, request, task_id):
        serializer = TaskDependencyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dep = services.add_dependency(
            task=request.task,
            depends_on_id=serializer.validated_data["depends_on_id"],
            actor_membership=request.workspace_membership,
        )
        return Response(TaskDependencySerializer(dep).data, status=status.HTTP_201_CREATED)


class TaskDependencyDeleteView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember, HasTaskAccess]

    @extend_schema(tags=["tasks"], summary="Remove a task dependency", responses={204: None})
    def delete(self, request, task_id, dependency_id):
        dep = get_object_or_404(TaskDependency, id=dependency_id, task=request.task)
        dep.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskTimeEntryListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember, HasTaskAccess]

    @extend_schema(
        tags=["tasks"],
        summary="List time entries for a task",
        responses={200: TimeEntrySerializer(many=True)},
    )
    def get(self, request, task_id):
        qs = selectors.list_task_time_entries(task=request.task)
        return _paginate(qs, request, TimeEntrySerializer)

    @extend_schema(
        tags=["tasks"],
        summary="Log a time entry on a task",
        request=TimeEntryCreateSerializer,
        responses={201: TimeEntrySerializer},
    )
    def post(self, request, task_id):
        serializer = TimeEntryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = services.log_time_entry(
            task=request.task,
            actor_membership=request.workspace_membership,
            **serializer.validated_data,
        )
        return Response(
            TimeEntrySerializer(entry, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class TaskTimeEntryDeleteView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember, HasTaskAccess]

    @extend_schema(tags=["tasks"], summary="Delete a time entry", responses={204: None})
    def delete(self, request, task_id, entry_id):
        entry = get_object_or_404(TimeEntry, id=entry_id, task=request.task)
        services.delete_time_entry(
            task=request.task,
            entry=entry,
            actor_membership=request.workspace_membership,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskActivityListView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember]

    @extend_schema(
        tags=["tasks"],
        summary="List activity history for a task",
        responses={200: TaskActivitySerializer(many=True)},
    )
    def get(self, request, task_id):
        qs = selectors.list_task_activity(task=request.task)
        return _paginate(qs, request, TaskActivitySerializer)
