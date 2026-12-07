from rest_framework import serializers

from apps.accounts.serializers import UserSerializer
from apps.audit.models import AuditLog

from .models import Workspace, WorkspaceInvitation, WorkspaceMember


class WorkspaceSerializer(serializers.ModelSerializer):
    current_user_role = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "logo_url",
            "is_archived",
            "archived_at",
            "is_suspended",
            "settings",
            "current_user_role",
            "member_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_logo_url(self, obj: Workspace) -> str | None:
        if not obj.logo:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.logo.url) if request else obj.logo.url

    def get_current_user_role(self, obj: Workspace) -> str | None:
        if hasattr(obj, "current_user_role"):
            return obj.current_user_role
        return self.context.get("current_user_role")

    def get_member_count(self, obj: Workspace) -> int:
        if hasattr(obj, "member_count"):
            return obj.member_count
        return obj.memberships.count()


class WorkspaceCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    description = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
    settings = serializers.DictField(required=False, default=dict)


class WorkspaceUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    settings = serializers.DictField(required=False)


class WorkspaceDeleteSerializer(serializers.Serializer):
    confirm_name = serializers.CharField(max_length=120)


class WorkspaceOwnershipTransferSerializer(serializers.Serializer):
    member_id = serializers.UUIDField()
    confirm_name = serializers.CharField(max_length=120)


class WorkspaceLogoUploadSerializer(serializers.Serializer):
    logo = serializers.ImageField()


class WorkspaceMemberSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = WorkspaceMember
        fields = ["id", "workspace_id", "user", "role", "joined_at"]
        read_only_fields = fields


class WorkspaceMemberRoleUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=WorkspaceMember.Role.choices)


class WorkspaceInvitationSerializer(serializers.ModelSerializer):
    workspace_name = serializers.CharField(source="workspace.name", read_only=True)
    invited_by_email = serializers.EmailField(source="invited_by.email", read_only=True)

    class Meta:
        model = WorkspaceInvitation
        fields = [
            "id",
            "workspace_id",
            "workspace_name",
            "email",
            "role",
            "status",
            "invited_by_email",
            "expires_at",
            "responded_at",
            "created_at",
        ]
        read_only_fields = fields


class WorkspaceInvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=255)
    role = serializers.ChoiceField(
        choices=WorkspaceMember.Role.choices,
        default=WorkspaceMember.Role.MEMBER,
    )


class WorkspaceInvitationActionSerializer(serializers.Serializer):
    token = serializers.CharField(required=False, allow_blank=False)
    invitation_id = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if not attrs.get("token") and not attrs.get("invitation_id"):
            raise serializers.ValidationError("Provide either token or invitation_id.")
        return attrs


class WorkspaceActivitySerializer(serializers.ModelSerializer):
    actor_email = serializers.SerializerMethodField()
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "action",
            "target_type",
            "target_id",
            "actor_email",
            "actor_name",
            "metadata",
            "created_at",
        ]
        read_only_fields = fields

    def get_actor_email(self, obj: AuditLog) -> str | None:
        return obj.actor.email if obj.actor else None

    def get_actor_name(self, obj: AuditLog) -> str | None:
        if not obj.actor:
            return None
        return obj.actor.full_name or obj.actor.email
