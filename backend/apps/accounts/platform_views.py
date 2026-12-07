from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog
from apps.common.permissions import IsPlatformAdmin
from apps.workspaces.models import Workspace
from apps.workspaces.serializers import WorkspaceActivitySerializer

from . import platform_services
from .models import User


class SuspensionReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class PlatformUserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "platform_role",
            "is_active",
            "is_email_verified",
            "is_suspended",
            "suspended_at",
            "suspended_reason",
            "created_at",
            "last_login",
        ]
        read_only_fields = fields


class PlatformWorkspaceSerializer(serializers.ModelSerializer):
    member_count = serializers.IntegerField(read_only=True)
    project_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Workspace
        fields = [
            "id",
            "name",
            "slug",
            "is_archived",
            "is_suspended",
            "suspended_at",
            "suspended_reason",
            "member_count",
            "project_count",
            "created_at",
        ]
        read_only_fields = fields


def _paginate(qs, request, serializer_class):
    paginator = PageNumberPagination()
    page = paginator.paginate_queryset(qs, request)
    serializer = serializer_class(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)


class PlatformAnalyticsView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(tags=["platform"], summary="Platform-wide usage analytics")
    def get(self, request):
        return Response(platform_services.get_platform_analytics())


class PlatformUserListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(
        tags=["platform"],
        summary="List all registered users",
        responses={200: PlatformUserSerializer(many=True)},
    )
    def get(self, request):
        qs = User.objects.all()
        search = request.query_params.get("search")
        if search:
            term = search.strip()
            qs = qs.filter(
                Q(email__icontains=term)
                | Q(first_name__icontains=term)
                | Q(last_name__icontains=term)
            )
        suspended = request.query_params.get("is_suspended")
        if suspended is not None:
            qs = qs.filter(is_suspended=suspended.lower() in ("true", "1", "yes"))
        role = request.query_params.get("platform_role")
        if role:
            qs = qs.filter(platform_role=role)
        return _paginate(qs, request, PlatformUserSerializer)


class PlatformUserSuspendView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(
        tags=["platform"],
        summary="Suspend a user account and revoke all active sessions",
        request=SuspensionReasonSerializer,
        responses={200: PlatformUserSerializer},
    )
    def post(self, request, user_id):
        target = get_object_or_404(User, id=user_id)
        serializer = SuspensionReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = platform_services.suspend_user(
            actor=request.user,
            target_user=target,
            reason=serializer.validated_data["reason"],
            request=request,
        )
        return Response(PlatformUserSerializer(updated).data)


class PlatformUserReactivateView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(
        tags=["platform"],
        summary="Reactivate a suspended user account",
        request=None,
        responses={200: PlatformUserSerializer},
    )
    def post(self, request, user_id):
        target = get_object_or_404(User, id=user_id)
        updated = platform_services.reactivate_user(
            actor=request.user, target_user=target, request=request
        )
        return Response(PlatformUserSerializer(updated).data)


class PlatformWorkspaceListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(
        tags=["platform"],
        summary="List all workspaces across the platform",
        responses={200: PlatformWorkspaceSerializer(many=True)},
    )
    def get(self, request):
        qs = Workspace.objects.annotate(
            member_count=Count("memberships", distinct=True),
            project_count=Count("projects", distinct=True),
        ).order_by("-created_at")
        search = request.query_params.get("search")
        if search:
            qs = qs.filter(name__icontains=search.strip())
        return _paginate(qs, request, PlatformWorkspaceSerializer)


class PlatformWorkspaceSuspendView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(
        tags=["platform"],
        summary="Suspend a workspace",
        request=SuspensionReasonSerializer,
        responses={200: PlatformWorkspaceSerializer},
    )
    def post(self, request, workspace_id):
        ws = get_object_or_404(Workspace, id=workspace_id)
        serializer = SuspensionReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        platform_services.suspend_workspace(
            actor=request.user,
            workspace=ws,
            reason=serializer.validated_data["reason"],
            request=request,
        )
        annotated = Workspace.objects.annotate(
            member_count=Count("memberships", distinct=True),
            project_count=Count("projects", distinct=True),
        ).get(id=ws.id)
        return Response(PlatformWorkspaceSerializer(annotated).data)


class PlatformWorkspaceReactivateView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(
        tags=["platform"],
        summary="Reactivate a suspended workspace",
        request=None,
        responses={200: PlatformWorkspaceSerializer},
    )
    def post(self, request, workspace_id):
        ws = get_object_or_404(Workspace, id=workspace_id)
        platform_services.reactivate_workspace(actor=request.user, workspace=ws, request=request)
        annotated = Workspace.objects.annotate(
            member_count=Count("memberships", distinct=True),
            project_count=Count("projects", distinct=True),
        ).get(id=ws.id)
        return Response(PlatformWorkspaceSerializer(annotated).data)


class PlatformAuditLogListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(
        tags=["platform"],
        summary="Inspect platform-wide audit logs",
        responses={200: WorkspaceActivitySerializer(many=True)},
    )
    def get(self, request):
        qs = AuditLog.objects.select_related("actor").order_by("-created_at")
        action = request.query_params.get("action")
        if action:
            qs = qs.filter(action__icontains=action.strip())
        workspace_id = request.query_params.get("workspace_id")
        if workspace_id:
            qs = qs.filter(workspace_id=workspace_id)
        return _paginate(qs, request, WorkspaceActivitySerializer)
