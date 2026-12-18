"""Sends emails over SMTP: OTP codes, and admin health alerts.

Module kept separate from the API routes so the email logic (and its
retry behaviour) can be tested or swapped out without touching main.py.
"""

import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger("weatherguy.email")

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_SENDER = os.getenv("SMTP_SENDER", "no-reply@weatherguy.local")
ADMIN_ALERT_EMAIL = os.getenv("ADMIN_ALERT_EMAIL", "")


def send_email(to_email: str, subject: str, body: str) -> bool:
    """Send one email. Returns True on success, False on failure.

    Never raises: a failed email must not crash the request that
    triggered it (see SYSTEM_DESIGN.md section 9 and 10).
    """
    if not SMTP_HOST:
        logger.warning("SMTP_HOST not configured, skipping email to %s", to_email)
        return False

    message = EmailMessage()
    message["From"] = SMTP_SENDER
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=5) as smtp_connection:
            smtp_connection.starttls()
            if SMTP_USER:
                smtp_connection.login(SMTP_USER, SMTP_PASSWORD)
            smtp_connection.send_message(message)
        return True
    except (smtplib.SMTPException, OSError) as error:
        logger.error("Failed to send email to %s: %s", to_email, error)
        return False


def send_email_with_retry(to_email: str, subject: str, body: str) -> bool:
    """Try to send an email, retry once on failure (per design doc)."""
    was_sent = send_email(to_email, subject, body)
    if was_sent:
        return True
    logger.info("Retrying email to %s after first failure", to_email)
    return send_email(to_email, subject, body)


def send_otp_email(to_email: str, otp_code: str) -> bool:
    """Send the OTP code used for the password reset flow."""
    subject = "Your WeatherGuy verification code"
    body = (
        f"Your one-time code is: {otp_code}\n\n"
        "This code expires in a few minutes. If you did not request this, "
        "you can ignore this email."
    )
    return send_email_with_retry(to_email, subject, body)


def send_health_alert_email(subject: str, message: str) -> bool:
    """Alert the admin/developer when the health check detects a problem."""
    if not ADMIN_ALERT_EMAIL:
        logger.warning("ADMIN_ALERT_EMAIL not configured, skipping health alert")
        return False
    return send_email_with_retry(ADMIN_ALERT_EMAIL, subject, message)
