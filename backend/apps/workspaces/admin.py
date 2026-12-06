from django.contrib import admin

from .models import Workspace, WorkspaceInvitation, WorkspaceMember


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "created_by", "is_archived", "created_at"]
    list_filter = ["is_archived"]
    search_fields = ["name", "slug"]


@admin.register(WorkspaceMember)
class WorkspaceMemberAdmin(admin.ModelAdmin):
    list_display = ["workspace", "user", "role", "joined_at"]
    list_filter = ["role"]
    search_fields = ["workspace__name", "user__email"]


@admin.register(WorkspaceInvitation)
class WorkspaceInvitationAdmin(admin.ModelAdmin):
    list_display = ["workspace", "email", "role", "status", "expires_at", "created_at"]
    list_filter = ["status", "role"]
    search_fields = ["workspace__name", "email"]
    readonly_fields = ["token_hash"]
