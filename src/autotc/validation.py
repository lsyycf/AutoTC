from __future__ import annotations

from collections import Counter

from email_validator import EmailNotValidError, validate_email

from .models import Teacher, utc_now


def email_is_valid(value: str) -> bool:
    if not value:
        return False
    try:
        validate_email(value, check_deliverability=False)
    except EmailNotValidError:
        return False
    return True


def validate_teachers(teachers: list[Teacher]) -> list[Teacher]:
    normalized_emails = [teacher.email.casefold() for teacher in teachers if teacher.email]
    duplicate_emails = {
        email for email, count in Counter(normalized_emails).items() if count > 1
    }

    for teacher in teachers:
        issues: list[str] = []
        if not teacher.email:
            issues.append("missing_email")
        elif not email_is_valid(teacher.email):
            issues.append("invalid_email")
        elif teacher.email.casefold() in duplicate_emails:
            issues.append("duplicate_email")
        if not teacher.homepage and not teacher.source_url:
            issues.append("missing_source")
        if not teacher.research_summary:
            issues.append("missing_research")

        teacher.issues = issues
        if teacher.status != "sent":
            if teacher.score in {1, 2}:
                teacher.status = "filtered"
            elif teacher.score == 0 or issues:
                teacher.status = "needs_info"
            elif teacher.score is not None and teacher.score >= 3:
                teacher.status = "shortlisted"
            else:
                teacher.status = "active"
        teacher.updated_at = utc_now()
    return teachers
