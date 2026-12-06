from rest_framework import serializers

from apps.accounts.serializers import UserSerializer

from .models import TaskAttachment, TaskComment


class TaskCommentSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    mentions = UserSerializer(many=True, read_only=True)

    class Meta:
        model = TaskComment
        fields = [
            "id",
            "task_id",
            "author",
            "body",
            "mentions",
            "is_edited",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TaskCommentCreateUpdateSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=5000)


class TaskAttachmentSerializer(serializers.ModelSerializer):
    uploader = UserSerializer(read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = TaskAttachment
        fields = [
            "id",
            "task_id",
            "uploader",
            "original_name",
            "content_type",
            "file_size",
            "file_url",
            "created_at",
        ]
        read_only_fields = fields

    def get_file_url(self, obj: TaskAttachment) -> str | None:
        if not obj.file:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.file.url) if request else obj.file.url


class TaskAttachmentUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
