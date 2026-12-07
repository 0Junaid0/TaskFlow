from django.urls import path

from .views import WorkspaceAnalyticsDashboardView

urlpatterns = [
    path(
        "workspaces/<uuid:workspace_id>/dashboard/",
        WorkspaceAnalyticsDashboardView.as_view(),
        name="workspace-analytics-dashboard",
    ),
]
