from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.tasks.permissions import IsTaskWorkspaceMember
from apps.workspaces.selectors import get_workspace_membership

from . import services
from .models import TaskAttachment, TaskComment
from .serializers import (
    TaskAttachmentSerializer,
    TaskAttachmentUploadSerializer,
    TaskCommentCreateUpdateSerializer,
    TaskCommentSerializer,
)


def _paginate(qs, request, serializer_class):
    paginator = PageNumberPagination()
    page = paginator.paginate_queryset(qs, request)
    serializer = serializer_class(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)


class TaskCommentListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember]

    @extend_schema(
        tags=["collaboration"],
        summary="List comments on a task",
        responses={200: TaskCommentSerializer(many=True)},
    )
    def get(self, request, task_id):
        qs = (
            TaskComment.objects.filter(task=request.task)
            .select_related("author", "author__profile")
            .prefetch_related("mentions", "mentions__profile")
        )
        return _paginate(qs, request, TaskCommentSerializer)

    @extend_schema(
        tags=["collaboration"],
        summary="Add a comment to a task (supports @email mentions)",
        request=TaskCommentCreateUpdateSerializer,
        responses={201: TaskCommentSerializer},
    )
    def post(self, request, task_id):
        serializer = TaskCommentCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = services.create_comment(
            task=request.task,
            actor_membership=request.workspace_membership,
            body=serializer.validated_data["body"],
        )
        return Response(
            TaskCommentSerializer(comment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class TaskCommentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _resolve(self, request, comment_id):
        comment = (
            TaskComment.objects.select_related("task__project__workspace", "author")
            .filter(id=comment_id)
            .first()
        )
        if comment is None:
            raise NotFound("Comment not found.")
        membership = get_workspace_membership(
            workspace_id=comment.task.project.workspace_id,
            user=request.user,
        )
        if membership is None:
            raise NotFound("Comment not found.")
        return comment, membership

    @extend_schema(
        tags=["collaboration"],
        summary="Edit own task comment",
        request=TaskCommentCreateUpdateSerializer,
        responses={200: TaskCommentSerializer},
    )
    def patch(self, request, comment_id):
        comment, membership = self._resolve(request, comment_id)
        serializer = TaskCommentCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = services.update_comment(
            comment=comment,
            actor_membership=membership,
            body=serializer.validated_data["body"],
        )
        return Response(TaskCommentSerializer(updated, context={"request": request}).data)

    @extend_schema(tags=["collaboration"], summary="Delete a task comment", responses={204: None})
    def delete(self, request, comment_id):
        comment, membership = self._resolve(request, comment_id)
        services.delete_comment(comment=comment, actor_membership=membership)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskAttachmentListUploadView(APIView):
    permission_classes = [IsAuthenticated, IsTaskWorkspaceMember]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        tags=["collaboration"],
        summary="List attachments on a task",
        responses={200: TaskAttachmentSerializer(many=True)},
    )
    def get(self, request, task_id):
        qs = TaskAttachment.objects.filter(task=request.task).select_related(
            "uploader", "uploader__profile"
        )
        return _paginate(qs, request, TaskAttachmentSerializer)

    @extend_schema(
        tags=["collaboration"],
        summary="Upload a file attachment to a task",
        request=TaskAttachmentUploadSerializer,
        responses={201: TaskAttachmentSerializer},
    )
    def post(self, request, task_id):
        serializer = TaskAttachmentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attachment = services.upload_attachment(
            task=request.task,
            actor_membership=request.workspace_membership,
            uploaded_file=serializer.validated_data["file"],
        )
        return Response(
            TaskAttachmentSerializer(attachment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class TaskAttachmentDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["collaboration"], summary="Delete a task attachment", responses={204: None}
    )
    def delete(self, request, attachment_id):
        attachment = (
            TaskAttachment.objects.select_related("task__project__workspace")
            .filter(id=attachment_id)
            .first()
        )
        if attachment is None:
            raise NotFound("Attachment not found.")
        membership = get_workspace_membership(
            workspace_id=attachment.task.project.workspace_id,
            user=request.user,
        )
        if membership is None:
            raise NotFound("Attachment not found.")
        services.delete_attachment(attachment=attachment, actor_membership=membership)
        return Response(status=status.HTTP_204_NO_CONTENT)
