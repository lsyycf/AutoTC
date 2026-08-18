from __future__ import annotations

import mimetypes
import random
import smtplib
import time
from collections.abc import Callable
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path
from typing import Any

from .config import Settings
from .models import Draft, ProjectState, Teacher, utc_now
from .storage import StateStore
from .workflow import reviewed_queue


def _attachment_paths(state: ProjectState, store: StateStore) -> list[tuple[Path, str]]:
    attachments: list[tuple[Path, str]] = []
    root = store.data_dir.resolve()
    for material in state.materials:
        if not material.attach_to_email:
            continue
        path = (root / material.relative_path).resolve()
        if root not in path.parents or not path.is_file():
            raise ValueError(f"Attachment is unavailable: {material.name}")
        attachments.append((path, material.name))
    return attachments


def build_message(
    settings: Settings,
    teacher: Teacher,
    draft: Draft,
    attachments: list[tuple[Path, str]],
) -> EmailMessage:
    sender = settings.smtp_from or settings.smtp_username or "sender@example.com"
    message = EmailMessage()
    message["From"] = sender
    message["To"] = teacher.email
    message["Subject"] = draft.subject
    message["Message-ID"] = make_msgid()
    message.set_content(draft.body)
    for path, display_name in attachments:
        content_type, _ = mimetypes.guess_type(display_name)
        maintype, subtype = (content_type or "application/octet-stream").split("/", 1)
        message.add_attachment(
            path.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=display_name,
        )
    return message


def _connect(settings: Settings) -> smtplib.SMTP:
    if settings.smtp_ssl:
        client: smtplib.SMTP = smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=30
        )
    else:
        client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30)
    client.ehlo()
    if settings.smtp_starttls:
        client.starttls()
        client.ehlo()
    client.login(settings.smtp_username, settings.smtp_password)
    return client


def run_send_queue(
    settings: Settings,
    store: StateStore,
    *,
    dry_run: bool,
    sleep_fn: Callable[[float], None] = time.sleep,
    random_fn: Callable[[float, float], float] = random.uniform,
    connect_fn: Callable[[Settings], Any] = _connect,
) -> list[dict[str, Any]]:
    state = store.load()
    queue = reviewed_queue(state)
    if not queue:
        raise ValueError("No reviewed, eligible drafts are queued")
    attachments = _attachment_paths(state, store)

    if not dry_run:
        if not settings.send_enabled:
            raise PermissionError("Live sending is disabled by AUTOTC_SEND_ENABLED")
        if not settings.smtp_configured:
            raise ValueError("SMTP settings are incomplete")
        if settings.send_delay_min < 0 or settings.send_delay_max < settings.send_delay_min:
            raise ValueError("Invalid send delay bounds")

    client = None if dry_run else connect_fn(settings)
    results: list[dict[str, Any]] = []
    try:
        for index, (teacher, draft) in enumerate(queue):
            message = build_message(settings, teacher, draft, attachments)
            result = {
                "teacher_id": teacher.id,
                "teacher_name": teacher.name,
                "email": teacher.email,
                "mode": "dry_run" if dry_run else "live",
                "timestamp": utc_now(),
            }
            try:
                if dry_run:
                    destination = store.outbox_dir / f"{teacher.id}.eml"
                    destination.write_bytes(message.as_bytes())
                    result.update({"status": "previewed", "file": destination.name})
                else:
                    client.send_message(message)
                    result.update({"status": "sent"})
                    teacher.status = "sent"
            except Exception as exc:  # Keep the rest of an approved queue observable.
                result.update({"status": "failed", "error": type(exc).__name__})
            results.append(result)
            state.send_log.append(result)
            store.save(state)
            if not dry_run and index < len(queue) - 1:
                sleep_fn(random_fn(settings.send_delay_min, settings.send_delay_max))
    finally:
        if client is not None:
            try:
                client.quit()
            except Exception:
                client.close()
    return results
