from django.contrib import admin

from .models import Label, Task, TaskActivityLog, TaskAssignee, TaskDependency, TaskLabel, TimeEntry


@admin.register(Label)
class LabelAdmin(admin.ModelAdmin):
    list_display = ["name", "color", "workspace"]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ["title", "project", "status", "priority", "due_date", "actual_hours"]
    list_filter = ["status", "priority"]
    search_fields = ["title", "description"]


admin.site.register(TaskAssignee)
admin.site.register(TaskLabel)
admin.site.register(TaskDependency)
admin.site.register(TimeEntry)
admin.site.register(TaskActivityLog)
