from __future__ import annotations

import hashlib
import re
from typing import Any

from .models import Teacher


FIELD_ALIASES = {
    "name": ("name", "teacher_name", "full_name"),
    "institution": ("institution", "university", "organization"),
    "department": ("department", "school", "faculty"),
    "title": ("title", "position", "rank"),
    "homepage": ("homepage", "profile_url", "url"),
    "email": ("email", "mail", "email_address"),
    "research_summary": (
        "research_summary",
        "research",
        "research_interests",
        "bio",
    ),
    "source_url": ("source_url", "source", "directory_url"),
}


def _first(record: dict[str, Any], aliases: tuple[str, ...]) -> Any:
    for key in aliases:
        value = record.get(key)
        if value not in (None, ""):
            return value
    return ""


def normalize_teacher(record: dict[str, Any]) -> Teacher:
    values = {field: _first(record, aliases) for field, aliases in FIELD_ALIASES.items()}
    if not str(values["name"]).strip():
        raise ValueError("Every teacher record needs a non-empty name")

    known = {alias for aliases in FIELD_ALIASES.values() for alias in aliases}
    known.update({"id", "score", "score_reason", "status", "issues", "extra"})
    extra = dict(record.get("extra") or {})
    extra.update({key: value for key, value in record.items() if key not in known})

    teacher_id = str(record.get("id") or "").strip()
    if not teacher_id:
        seed = "|".join(
            str(values[key]).strip().casefold()
            for key in ("name", "institution", "homepage", "source_url")
        )
        teacher_id = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]

    return Teacher(
        id=re.sub(r"[^A-Za-z0-9._-]", "-", teacher_id)[:80],
        **values,
        extra=extra,
    )


def normalize_import(payload: object) -> list[Teacher]:
    records = payload.get("teachers") if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise ValueError("Expected a JSON array or an object with a teachers array")
    if any(not isinstance(record, dict) for record in records):
        raise ValueError("Every item in teachers must be a JSON object")
    teachers = [normalize_teacher(record) for record in records]
    ids = [teacher.id for teacher in teachers]
    if len(ids) != len(set(ids)):
        raise ValueError("Teacher IDs must be unique within an import")
    return teachers
