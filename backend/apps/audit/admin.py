from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["action", "actor", "workspace_id", "target_type", "ip_address", "created_at"]
    list_filter = ["action", "target_type"]
    search_fields = ["action", "actor__email", "target_id"]
    readonly_fields = [
        "id",
        "actor",
        "workspace_id",
        "action",
        "target_type",
        "target_id",
        "ip_address",
        "user_agent",
        "metadata",
        "created_at",
        "updated_at",
    ]
