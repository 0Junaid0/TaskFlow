from decimal import Decimal

from rest_framework import serializers

from apps.tasks.models import Task

from .models import AIGeneration


class GenerateTasksRequestSerializer(serializers.Serializer):
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    max_tasks = serializers.IntegerField(required=False, default=6, min_value=2, max_value=15)


class ApplyGeneratedTaskItemSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=4000,
    )
    priority = serializers.ChoiceField(
        choices=Task.Priority.choices,
        required=False,
        default=Task.Priority.MEDIUM,
    )
    estimated_hours = serializers.DecimalField(
        max_digits=7,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.00"),
    )


class ApplyGeneratedTasksRequestSerializer(serializers.Serializer):
    tasks = ApplyGeneratedTaskItemSerializer(many=True, min_length=1, max_length=15)


class GenerateDescriptionRequestSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    context = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)


class AIGenerationSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True, default=None)
    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = AIGeneration
        fields = [
            "id",
            "workspace_id",
            "project_id",
            "project_name",
            "user_email",
            "user_name",
            "feature",
            "provider",
            "model_name",
            "prompt_input",
            "output_data",
            "status",
            "latency_ms",
            "created_at",
        ]
        read_only_fields = fields
