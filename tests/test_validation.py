import pytest

from autotc.models import Teacher
from autotc.normalization import normalize_import
from autotc.validation import validate_teachers


def test_missing_and_duplicate_email_are_explicit():
    teachers = [
        Teacher(id="a", name="A", email="same@example.edu", research_summary="ML", homepage="https://example.edu/a"),
        Teacher(id="b", name="B", email="SAME@example.edu", research_summary="Robotics", homepage="https://example.edu/b"),
        Teacher(id="c", name="C", email="", research_summary="", homepage="https://example.edu/c"),
    ]

    validate_teachers(teachers)

    assert teachers[0].issues == ["duplicate_email"]
    assert teachers[1].issues == ["duplicate_email"]
    assert teachers[0].status == "needs_info"
    assert "missing_email" in teachers[2].issues
    assert "missing_research" in teachers[2].issues


def test_score_bands_are_reversible():
    teachers = [
        Teacher(id="zero", name="Zero", score=0, research_summary="", homepage="https://example.edu/0"),
        Teacher(id="low", name="Low", score=2, email="low@example.edu", research_summary="x", homepage="https://example.edu/1"),
        Teacher(id="high", name="High", score=5, email="high@example.edu", research_summary="x", homepage="https://example.edu/2"),
    ]
    validate_teachers(teachers)
    assert [teacher.status for teacher in teachers] == ["needs_info", "filtered", "shortlisted"]


def test_import_rejects_duplicate_ids_and_non_objects():
    with pytest.raises(ValueError, match="unique"):
        normalize_import([{"id": "same", "name": "A"}, {"id": "same", "name": "B"}])
    with pytest.raises(ValueError, match="JSON object"):
        normalize_import([{"name": "A"}, "not-a-record"])
