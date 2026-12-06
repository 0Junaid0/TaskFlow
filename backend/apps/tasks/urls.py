from django.urls import path

from apps.collaboration.views import TaskAttachmentListUploadView, TaskCommentListCreateView

from .views import (
    TaskActivityListView,
    TaskDependencyCreateView,
    TaskDependencyDeleteView,
    TaskDetailView,
    TaskDuplicateView,
    TaskTimeEntryDeleteView,
    TaskTimeEntryListCreateView,
)

urlpatterns = [
    path("<uuid:task_id>/", TaskDetailView.as_view(), name="task-detail"),
    path("<uuid:task_id>/duplicate/", TaskDuplicateView.as_view(), name="task-duplicate"),
    path(
        "<uuid:task_id>/dependencies/",
        TaskDependencyCreateView.as_view(),
        name="task-dependencies",
    ),
    path(
        "<uuid:task_id>/dependencies/<uuid:dependency_id>/",
        TaskDependencyDeleteView.as_view(),
        name="task-dependency-delete",
    ),
    path(
        "<uuid:task_id>/time-entries/",
        TaskTimeEntryListCreateView.as_view(),
        name="task-time-entries",
    ),
    path(
        "<uuid:task_id>/time-entries/<uuid:entry_id>/",
        TaskTimeEntryDeleteView.as_view(),
        name="task-time-entry-delete",
    ),
    path("<uuid:task_id>/activity/", TaskActivityListView.as_view(), name="task-activity"),
    path("<uuid:task_id>/comments/", TaskCommentListCreateView.as_view(), name="task-comments"),
    path(
        "<uuid:task_id>/attachments/",
        TaskAttachmentListUploadView.as_view(),
        name="task-attachments",
    ),
]
