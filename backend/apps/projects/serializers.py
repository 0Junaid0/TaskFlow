from rest_framework import serializers

from apps.accounts.serializers import UserSerializer
from apps.workspaces.serializers import WorkspaceActivitySerializer

from .models import Project, ProjectMember


class ProjectSerializer(serializers.ModelSerializer):
    manager = UserSerializer(read_only=True)
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id",
            "workspace_id",
            "name",
            "key",
            "description",
            "status",
            "priority",
            "manager",
            "start_date",
            "deadline",
            "progress",
            "archived_at",
            "member_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_member_count(self, obj: Project) -> int:
        if hasattr(obj, "member_count"):
            return obj.member_count
        return obj.memberships.count()


class ProjectCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=160)
    key = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    description = serializers.CharField(
        max_length=4000, required=False, allow_blank=True, default=""
    )
    status = serializers.ChoiceField(
        choices=Project.Status.choices,
        default=Project.Status.PLANNING,
    )
    priority = serializers.ChoiceField(
        choices=Project.Priority.choices,
        default=Project.Priority.MEDIUM,
    )
    manager_id = serializers.UUIDField(required=False, allow_null=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    deadline = serializers.DateField(required=False, allow_null=True)


class ProjectUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=160, required=False)
    description = serializers.CharField(max_length=4000, required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=Project.Status.choices, required=False)
    priority = serializers.ChoiceField(choices=Project.Priority.choices, required=False)
    manager_id = serializers.UUIDField(required=False, allow_null=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    deadline = serializers.DateField(required=False, allow_null=True)
    progress = serializers.IntegerField(min_value=0, max_value=100, required=False)


class ProjectDeleteSerializer(serializers.Serializer):
    confirm_name = serializers.CharField(max_length=160)


class ProjectMemberSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = ProjectMember
        fields = ["id", "project_id", "user", "role", "created_at"]
        read_only_fields = fields


class ProjectMemberAddSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()
    role = serializers.ChoiceField(
        choices=ProjectMember.Role.choices,
        default=ProjectMember.Role.CONTRIBUTOR,
    )


class ProjectActivitySerializer(WorkspaceActivitySerializer):
    pass
