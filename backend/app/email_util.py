"""SMTP checklist email. The recipient address is used once to send and is never
written to any table, log or file — only the portal id and item count are logged.
"""

from __future__ import annotations

import os
import smtplib
from email.mime.text import MIMEText

from .checklist import get_checklist


def send_checklist_email(portal: str, email: str) -> tuple[bool, str | None]:
    host = os.environ.get("SMTP_HOST")
    port = os.environ.get("SMTP_PORT")
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")

    if not all([host, port, user, password]):
        return False, "SMTP not configured"

    items = get_checklist(portal)
    if not items:
        return False, f"no checklist for portal '{portal}'"

    body_lines = [f"[{'required' if it['required'] else 'optional'}] {it['label']}" for it in items]
    body = "FormSaathi preparation checklist:\n\n" + "\n".join(f"- {line}" for line in body_lines)
    message = MIMEText(body, "plain", "utf-8")
    message["Subject"] = "Your FormSaathi document checklist"
    message["From"] = user
    message["To"] = email

    try:
        with smtplib.SMTP(host, int(port), timeout=15) as server:
            server.starttls()
            server.login(user, password)
            server.sendmail(user, [email], message.as_string())
    except Exception as exc:
        return False, str(exc)
    return True, None
