from django.contrib import admin

from .models import AIGeneration


@admin.register(AIGeneration)
class AIGenerationAdmin(admin.ModelAdmin):
    list_display = ("feature", "provider", "project", "user", "status", "latency_ms", "created_at")
    list_filter = ("feature", "provider", "status")
    search_fields = ("user__email", "project__name")
    readonly_fields = ("created_at", "updated_at")
