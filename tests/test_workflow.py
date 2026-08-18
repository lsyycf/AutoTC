from __future__ import annotations

from pathlib import Path

from autotc.mailer import run_send_queue
from autotc.models import Material
from autotc.normalization import normalize_import
from autotc.providers import MockProvider
from autotc.storage import StateStore
from autotc.workflow import generate_drafts, import_teachers, score_teachers


def test_mock_score_draft_and_dry_run(store: StateStore, settings):
    teachers = normalize_import({
        "teachers": [
            {"id": "good", "name": "Ada Example", "email": "ada@example.edu", "research_summary": "Reliable ML", "homepage": "https://example.edu/ada", "mock_score": 4},
            {"id": "needs", "name": "Lin Example", "email": "", "research_summary": "", "homepage": "https://example.edu/lin", "mock_score": 0},
        ]
    })
    import_teachers(store, teachers)
    state = store.load()
    state.candidate_profile = "I work on reliable machine learning systems."
    state.letter_template = "Hello {teacher_name},\n\n{candidate_profile}"
    store.save(state)

    score_teachers(store, MockProvider())
    state = store.load()
    assert state.teachers[0].status == "shortlisted"
    assert state.teachers[1].status == "needs_info"

    generate_drafts(store, MockProvider())
    state = store.load()
    assert "good" in state.drafts
    state.drafts["good"].reviewed = True
    attachment = store.data_dir / "uploads" / "cv.txt"
    attachment.write_text("Example attachment", encoding="utf-8")
    state.materials.append(Material(name="cv.txt", kind="attachment", relative_path="uploads/cv.txt", attach_to_email=True, size=18))
    store.save(state)

    result = run_send_queue(settings, store, dry_run=True)
    assert result[0]["status"] == "previewed"
    assert (store.outbox_dir / "good.eml").exists()
    assert store.load().teachers[0].status == "shortlisted"


def test_live_provider_is_never_needed_for_mock_path(store: StateStore, settings):
    assert settings.model_configured is False
    assert settings.smtp_configured is False
