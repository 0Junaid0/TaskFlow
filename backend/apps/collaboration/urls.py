from django.urls import path

from .views import TaskAttachmentDeleteView, TaskCommentDetailView

urlpatterns = [
    path("comments/<uuid:comment_id>/", TaskCommentDetailView.as_view(), name="comment-detail"),
    path(
        "attachments/<uuid:attachment_id>/",
        TaskAttachmentDeleteView.as_view(),
        name="attachment-delete",
    ),
]
