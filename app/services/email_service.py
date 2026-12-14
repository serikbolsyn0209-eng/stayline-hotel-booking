from datetime import datetime, timezone
from email.message import EmailMessage
import smtplib

from app.config import EMAIL_LOG_FILE, SMTP_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USER


def send_email_notification(recipient: str, subject: str, body: str) -> bool:
    """
    Send email via SMTP if configured; otherwise safely log the message to
    email_notifications.log so the platform works offline without external credentials.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    log_entry = (
        f"================ EMAIL NOTIFICATION [{timestamp}] ================\n"
        f"To: {recipient}\n"
        f"Subject: {subject}\n"
        f"------------------------------------------------------------------\n"
        f"{body}\n"
        f"==================================================================\n\n"
    )
    try:
        with open(EMAIL_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except OSError:
        pass

    if not SMTP_HOST:
        return True

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = SMTP_FROM
        msg["To"] = recipient
        msg.set_content(body)

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=8) as server:
            server.starttls()
            if SMTP_USER and SMTP_PASSWORD:
                server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception:
        return False
