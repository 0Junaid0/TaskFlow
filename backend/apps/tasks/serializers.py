from decimal import Decimal

from rest_framework import serializers

from apps.accounts.serializers import UserSerializer

from .models import Label, Task, TaskActivityLog, TaskDependency, TimeEntry


class LabelSerializer(serializers.ModelSerializer):
    class Meta:
        model = Label
        fields = ["id", "workspace_id", "name", "color", "created_at"]
        read_only_fields = fields


class LabelCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=50)
    color = serializers.RegexField(regex=r"^#[0-9a-fA-F]{6}$", default="#3b82f6")


class TaskDependencySerializer(serializers.ModelSerializer):
    depends_on_title = serializers.CharField(source="depends_on.title", read_only=True)
    depends_on_status = serializers.CharField(source="depends_on.status", read_only=True)

    class Meta:
        model = TaskDependency
        fields = ["id", "depends_on_id", "depends_on_title", "depends_on_status", "created_at"]
        read_only_fields = fields


class TaskSerializer(serializers.ModelSerializer):
    reporter = UserSerializer(read_only=True)
    assignees = serializers.SerializerMethodField()
    labels = serializers.SerializerMethodField()
    dependencies = TaskDependencySerializer(many=True, read_only=True)
    subtask_count = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id",
            "project_id",
            "parent_task_id",
            "title",
            "description",
            "status",
            "priority",
            "position",
            "reporter",
            "assignees",
            "labels",
            "dependencies",
            "subtask_count",
            "start_date",
            "due_date",
            "estimated_hours",
            "actual_hours",
            "completed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_assignees(self, obj: Task):
        users = [link.user for link in obj.assignee_links.all()]
        return UserSerializer(users, many=True, context=self.context).data

    def get_labels(self, obj: Task):
        labels = [link.label for link in obj.label_links.all()]
        return LabelSerializer(labels, many=True).data

    def get_subtask_count(self, obj: Task) -> int:
        if hasattr(obj, "subtask_count"):
            return obj.subtask_count
        return obj.subtasks.count()


class TaskCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    status = serializers.ChoiceField(choices=Task.Status.choices, default=Task.Status.TODO)
    priority = serializers.ChoiceField(choices=Task.Priority.choices, default=Task.Priority.MEDIUM)
    parent_task_id = serializers.UUIDField(required=False, allow_null=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    estimated_hours = serializers.DecimalField(
        max_digits=7,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        allow_null=True,
    )
    assignee_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )
    label_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )


class TaskUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=Task.Status.choices, required=False)
    priority = serializers.ChoiceField(choices=Task.Priority.choices, required=False)
    position = serializers.IntegerField(min_value=0, required=False)
    parent_task_id = serializers.UUIDField(required=False, allow_null=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    estimated_hours = serializers.DecimalField(
        max_digits=7,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        allow_null=True,
    )
    assignee_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    label_ids = serializers.ListField(child=serializers.UUIDField(), required=False)


class TaskDependencyCreateSerializer(serializers.Serializer):
    depends_on_id = serializers.UUIDField()


class TimeEntrySerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = TimeEntry
        fields = ["id", "task_id", "user", "hours", "logged_date", "note", "created_at"]
        read_only_fields = fields


class TimeEntryCreateSerializer(serializers.Serializer):
    hours = serializers.DecimalField(max_digits=6, decimal_places=2, min_value=Decimal("0.01"))
    logged_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class TaskActivitySerializer(serializers.ModelSerializer):
    actor_email = serializers.SerializerMethodField()
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = TaskActivityLog
        fields = ["id", "action", "details", "actor_email", "actor_name", "created_at"]
        read_only_fields = fields

    def get_actor_email(self, obj: TaskActivityLog) -> str | None:
        return obj.actor.email if obj.actor else None

    def get_actor_name(self, obj: TaskActivityLog) -> str | None:
        if not obj.actor:
            return None
        return obj.actor.full_name or obj.actor.email


class TaskBulkOperationSerializer(serializers.Serializer):
    task_ids = serializers.ListField(child=serializers.UUIDField(), min_length=1)
    action = serializers.ChoiceField(choices=["update", "delete"])
    status = serializers.ChoiceField(choices=Task.Status.choices, required=False)
    priority = serializers.ChoiceField(choices=Task.Priority.choices, required=False)
    assignee_id = serializers.UUIDField(required=False)
