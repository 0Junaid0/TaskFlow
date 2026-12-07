from django.urls import path

from .views import PersonalAnalyticsDashboardView, WorkspaceAnalyticsDashboardView

urlpatterns = [
    path(
        "personal/dashboard/",
        PersonalAnalyticsDashboardView.as_view(),
        name="personal-analytics-dashboard",
    ),
    path(
        "workspaces/<uuid:workspace_id>/dashboard/",
        WorkspaceAnalyticsDashboardView.as_view(),
        name="workspace-analytics-dashboard",
    ),
]
