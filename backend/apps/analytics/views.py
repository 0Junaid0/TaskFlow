from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.workspaces.permissions import IsWorkspaceMember

from .selectors import get_workspace_analytics
from .serializers import WorkspaceAnalyticsSerializer


class WorkspaceAnalyticsDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember]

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
