from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


TeacherStatus = Literal["active", "needs_info", "shortlisted", "filtered", "sent"]


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class Teacher(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    name: str
    institution: str = ""
    department: str = ""
    title: str = ""
    homepage: str = ""
    email: str = ""
    research_summary: str = ""
    source_url: str = ""
    score: int | None = Field(default=None, ge=0, le=5)
    score_reason: str = ""
    status: TeacherStatus = "active"
    issues: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)

    @field_validator(
        "id",
        "name",
        "institution",
        "department",
        "title",
        "homepage",
        "email",
        "research_summary",
        "source_url",
        mode="before",
    )
    @classmethod
    def normalize_text(cls, value: object) -> str:
        return "" if value is None else str(value).strip()


class Draft(BaseModel):
    teacher_id: str
    subject: str
    body: str
    reviewed: bool = False
    provider: str = ""
    updated_at: str = Field(default_factory=utc_now)


class Material(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    name: str
    kind: Literal["profile", "template", "attachment"]
    relative_path: str
    attach_to_email: bool = False
    size: int = 0


class ProjectState(BaseModel):
    version: int = 1
    sources: list[str] = Field(default_factory=list)
    candidate_profile: str = ""
    letter_template: str = ""
    teachers: list[Teacher] = Field(default_factory=list)
    drafts: dict[str, Draft] = Field(default_factory=dict)
    materials: list[Material] = Field(default_factory=list)
    send_log: list[dict[str, Any]] = Field(default_factory=list)
    active_job: dict[str, Any] | None = None
    updated_at: str = Field(default_factory=utc_now)
