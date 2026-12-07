from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimeStampedModel
from apps.projects.models import Project
from apps.workspaces.models import Workspace


class AIGeneration(UUIDTimeStampedModel):
    """Persisted audit & history record of an AI Assistant invocation."""

    class Feature(models.TextChoices):
        GENERATE_TASKS = "generate_tasks", "Generate Tasks"
        SUGGEST_PRIORITIES = "suggest_priorities", "Suggest Priorities"
        GENERATE_DESCRIPTION = "generate_description", "Generate Description"
        SUMMARIZE_PROGRESS = "summarize_progress", "Summarize Progress"
        DEADLINE_RISKS = "deadline_risks", "Deadline Risks"
        WEEKLY_REPORT = "weekly_report", "Weekly Report"

    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="ai_generations",
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="ai_generations",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_generations",
    )
    feature = models.CharField(max_length=32, choices=Feature.choices, db_index=True)
    provider = models.CharField(max_length=32, default="heuristic")
    model_name = models.CharField(max_length=100, blank=True, default="")
    prompt_input = models.JSONField(default=dict, blank=True)
    output_data = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.COMPLETED,
    )
    latency_ms = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "-created_at"]),
            models.Index(fields=["workspace", "-created_at"]),
            models.Index(fields=["user", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.feature} ({self.provider})"
