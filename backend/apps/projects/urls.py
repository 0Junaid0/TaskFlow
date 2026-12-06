from django.urls import path

from apps.tasks.views import ProjectTaskBulkView, ProjectTaskListCreateView

from .views import (
    ProjectActivityListView,
    ProjectArchiveView,
    ProjectDetailView,
    ProjectMemberListAddView,
    ProjectMemberRemoveView,
    ProjectUnarchiveView,
)

urlpatterns = [
    path("<uuid:project_id>/", ProjectDetailView.as_view(), name="project-detail"),
    path("<uuid:project_id>/archive/", ProjectArchiveView.as_view(), name="project-archive"),
    path("<uuid:project_id>/unarchive/", ProjectUnarchiveView.as_view(), name="project-unarchive"),
    path("<uuid:project_id>/members/", ProjectMemberListAddView.as_view(), name="project-members"),
    path(
        "<uuid:project_id>/members/<uuid:member_id>/",
        ProjectMemberRemoveView.as_view(),
        name="project-member-remove",
    ),
    path(
        "<uuid:project_id>/activity/",
        ProjectActivityListView.as_view(),
        name="project-activity",
    ),
    path(
        "<uuid:project_id>/tasks/",
        ProjectTaskListCreateView.as_view(),
        name="project-tasks",
    ),
    path(
        "<uuid:project_id>/tasks/bulk/",
        ProjectTaskBulkView.as_view(),
        name="project-tasks-bulk",
    ),
]
