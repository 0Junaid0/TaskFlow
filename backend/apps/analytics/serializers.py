from rest_framework import serializers


class AnalyticsSummarySerializer(serializers.Serializer):
    total_projects = serializers.IntegerField()
    active_projects = serializers.IntegerField()
    completed_projects = serializers.IntegerField()
    total_tasks = serializers.IntegerField()
    completed_tasks = serializers.IntegerField()
    overdue_tasks = serializers.IntegerField()
    assigned_tasks = serializers.IntegerField()
    my_assigned_tasks = serializers.IntegerField()
    weekly_completion_rate = serializers.FloatField()
    completed_last_7_days = serializers.IntegerField()


class DailyTrendSerializer(serializers.Serializer):
    date = serializers.CharField()
    completed = serializers.IntegerField()


class StatusCountSerializer(serializers.Serializer):
    status = serializers.CharField()
    count = serializers.IntegerField()


class PriorityCountSerializer(serializers.Serializer):
    priority = serializers.CharField()
    count = serializers.IntegerField()


class ProjectProgressItemSerializer(serializers.Serializer):
    id = serializers.CharField()
    key = serializers.CharField()
    name = serializers.CharField()
    status = serializers.CharField()
    progress = serializers.IntegerField()
    total_tasks = serializers.IntegerField()
    completed_tasks = serializers.IntegerField()
    overdue_tasks = serializers.IntegerField()


class TeamWorkloadItemSerializer(serializers.Serializer):
    user_id = serializers.CharField()
    name = serializers.CharField()
    email = serializers.EmailField()
    role = serializers.CharField()
    assigned_total = serializers.IntegerField()
    in_progress = serializers.IntegerField()
    completed = serializers.IntegerField()
    overdue = serializers.IntegerField()


class WorkspaceAnalyticsSerializer(serializers.Serializer):
    workspace_id = serializers.CharField()
    summary = AnalyticsSummarySerializer()
    weekly_trend = DailyTrendSerializer(many=True)
    tasks_by_status = StatusCountSerializer(many=True)
    tasks_by_priority = PriorityCountSerializer(many=True)
    project_progress = ProjectProgressItemSerializer(many=True)
    team_workload = TeamWorkloadItemSerializer(many=True)
