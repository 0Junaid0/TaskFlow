from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_verification_email_task(self, *, email: str, first_name: str, verification_url: str):
    greeting = f"Hi {first_name}," if first_name else "Hi,"
    subject = "Verify your TaskFlow email address"
    message = (
        f"{greeting}\n\n"
        "Welcome to TaskFlow! Please verify your email address by visiting the link below:\n\n"
        f"{verification_url}\n\n"
        "This link expires in 24 hours. If you did not create a TaskFlow account, "
        "you can safely ignore this email."
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_password_reset_email_task(self, *, email: str, first_name: str, reset_url: str):
    greeting = f"Hi {first_name}," if first_name else "Hi,"
    subject = "Reset your TaskFlow password"
    message = (
        f"{greeting}\n\n"
        "We received a request to reset your TaskFlow password. "
        "Click the link below to choose a new password:\n\n"
        f"{reset_url}\n\n"
        "This link expires in 1 hour. If you did not request a password reset, "
        "you can ignore this email."
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )
