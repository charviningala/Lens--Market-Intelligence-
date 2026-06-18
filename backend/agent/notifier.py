"""
agent/notifier.py
──────────────────
Optional email delivery of the morning brief via SMTP.

Enable by setting in .env:
  EMAIL_ENABLED=true
  SMTP_HOST=smtp.gmail.com
  SMTP_PORT=587
  SMTP_USER=youraddress@gmail.com
  SMTP_PASSWORD=your-16-char-app-password   (Gmail: Google Account > Security > App Passwords)
  EMAIL_TO=youraddress@gmail.com

If EMAIL_ENABLED is false/unset, send_brief_email() is a safe no-op.
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import get_settings

settings = get_settings()


def send_brief_email(brief_text: str, brief_date: str) -> bool:
    """
    Sends the morning brief by email. Returns True if sent, False if
    skipped (disabled / misconfigured) or failed (logged, never raises —
    a failed email should never break the agent loop).
    """
    if not getattr(settings, "email_enabled", False):
        return False

    required = [
        getattr(settings, "smtp_host", None),
        getattr(settings, "smtp_port", None),
        getattr(settings, "smtp_user", None),
        getattr(settings, "smtp_password", None),
        getattr(settings, "email_to", None),
    ]
    if not all(required):
        print("Email: EMAIL_ENABLED is true but SMTP settings are incomplete, skipping")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"Lens Morning Brief — {brief_date}"
        msg["From"] = settings.smtp_user
        msg["To"] = settings.email_to

        # Plain-text fallback
        msg.attach(MIMEText(brief_text, "plain"))

        # Light HTML wrapper so links/formatting render in most mail clients
        html_body = brief_text.replace("\n", "<br>")
        html = f"""
        <html><body style="font-family: -apple-system, sans-serif; max-width: 600px; color: #1a1a2e;">
            <h2 style="color: #00D4FF;">Lens Morning Brief — {brief_date}</h2>
            <div>{html_body}</div>
            <p style="margin-top: 24px; font-size: 12px; color: #888;">
                Sent automatically by Lens.
            </p>
        </body></html>
        """
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP(settings.smtp_host, int(settings.smtp_port)) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)

        print(f"Email: brief sent to {settings.email_to}")
        return True

    except Exception as e:
        print(f"Email: failed to send brief — {e}")
        return False