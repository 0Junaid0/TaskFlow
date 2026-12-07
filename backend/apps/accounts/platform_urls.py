from django.urls import path

from .platform_views import (
    PlatformAnalyticsView,
    PlatformAuditLogListView,
    PlatformUserListView,
    PlatformUserReactivateView,
    PlatformUserSuspendView,
    PlatformWorkspaceListView,
    PlatformWorkspaceReactivateView,
    PlatformWorkspaceSuspendView,
)

urlpatterns = [
    path("analytics/", PlatformAnalyticsView.as_view(), name="platform-analytics"),
    path("users/", PlatformUserListView.as_view(), name="platform-users"),
    path(
        "users/<uuid:user_id>/suspend/",
        PlatformUserSuspendView.as_view(),
        name="platform-user-suspend",
    ),
    path(
        "users/<uuid:user_id>/reactivate/",
        PlatformUserReactivateView.as_view(),
        name="platform-user-reactivate",
    ),
    path("workspaces/", PlatformWorkspaceListView.as_view(), name="platform-workspaces"),
    path(
        "workspaces/<uuid:workspace_id>/suspend/",
        PlatformWorkspaceSuspendView.as_view(),
        name="platform-workspace-suspend",
    ),
    path(
        "workspaces/<uuid:workspace_id>/reactivate/",
        PlatformWorkspaceReactivateView.as_view(),
        name="platform-workspace-reactivate",
    ),
    path("audit-logs/", PlatformAuditLogListView.as_view(), name="platform-audit-logs"),
]
