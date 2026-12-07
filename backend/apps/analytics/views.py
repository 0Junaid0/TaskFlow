from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.workspaces.permissions import CONTRIBUTOR_ROLES, HasWorkspaceRole, IsWorkspaceMember

from .selectors import get_personal_analytics, get_workspace_analytics
from .serializers import WorkspaceAnalyticsSerializer


class WorkspaceAnalyticsDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember, HasWorkspaceRole]
    allowed_roles = CONTRIBUTOR_ROLES  # Guests cannot view internal workspace analytics

    @extend_schema(
        tags=["analytics"],
        summary="Retrieve real-time database analytics for a workspace",
        responses={200: WorkspaceAnalyticsSerializer},
    )
    def get(self, request, workspace_id):
        project_id = request.query_params.get("project_id")
        data = get_workspace_analytics(
            workspace=request.workspace,
            user=request.user,
            project_id=project_id,
        )
        return Response(WorkspaceAnalyticsSerializer(data).data)


class PersonalAnalyticsDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["analytics"],
        summary="Retrieve personal productivity analytics for the authenticated user",
        responses={200: WorkspaceAnalyticsSerializer},
    )
    def get(self, request):
        data = get_personal_analytics(user=request.user)
        return Response(WorkspaceAnalyticsSerializer(data).data)
