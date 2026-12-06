from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Task


@shared_task
def check_due_date_reminders_task() -> int:
    """Find tasks due within 24 hours (or overdue) and email assignees."""
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)

    due_tasks = (
        Task.objects.filter(due_date__lte=tomorrow)
        .exclude(status__in=[Task.Status.DONE, Task.Status.CANCELLED])
        .select_related("project")
        .prefetch_related("assignee_links__user")
    )

    sent_count = 0
    for task in due_tasks:
        is_overdue = task.due_date < today
        label = "Overdue" if is_overdue else "Due soon"
        for link in task.assignee_links.all():
            send_mail(
                subject=f"[{task.project.key}] {label}: {task.title}",
                message=(
                    f"Hi {link.user.first_name or link.user.email},\n\n"
                    f"Task \"{task.title}\" in project {task.project.name} "
                    f"has due date {task.due_date} ({label.lower()}).\n"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[link.user.email],
                fail_silently=True,
            )
            sent_count += 1
    return sent_count
