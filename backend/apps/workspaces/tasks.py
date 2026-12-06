from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_workspace_invitation_email_task(
    self,
    *,
    email: str,
    workspace_name: str,
    role: str,
    inviter_name: str,
    accept_url: str,
):
    subject = f"You're invited to join {workspace_name} on TaskFlow"
    message = (
        f"Hi,\n\n"
        f"{inviter_name} invited you to join the \"{workspace_name}\" workspace on TaskFlow "
        f"as a {role.replace('_', ' ').title()}.\n\n"
        f"Accept or decline the invitation here:\n{accept_url}\n\n"
        "This invitation expires in 7 days."
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )
