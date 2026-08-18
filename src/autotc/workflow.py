from __future__ import annotations

from collections.abc import Iterable

from .models import Draft, ProjectState, Teacher, utc_now
from .providers import OutreachProvider
from .storage import StateStore
from .validation import validate_teachers


def import_teachers(
    store: StateStore, teachers: Iterable[Teacher], replace: bool = True
) -> ProjectState:
    state = store.load()
    incoming = list(teachers)
    if replace:
        state.teachers = incoming
        state.drafts = {}
    else:
        merged = {teacher.id: teacher for teacher in state.teachers}
        merged.update({teacher.id: teacher for teacher in incoming})
        state.teachers = list(merged.values())
    validate_teachers(state.teachers)
    return store.save(state)


def score_teachers(
    store: StateStore, provider: OutreachProvider, batch_size: int = 12
) -> ProjectState:
    state = store.load()
    if not state.candidate_profile.strip():
        raise ValueError("Candidate profile is required before scoring")
    candidates = [teacher for teacher in state.teachers if teacher.status != "sent"]
    for offset in range(0, len(candidates), batch_size):
        batch = candidates[offset : offset + batch_size]
        results = provider.score(state.candidate_profile, batch)
        for teacher in batch:
            result = results[teacher.id]
            teacher.score = int(result["score"])
            teacher.score_reason = str(result.get("reason") or "")
            teacher.updated_at = utc_now()
    validate_teachers(state.teachers)
    return store.save(state)


def generate_drafts(store: StateStore, provider: OutreachProvider) -> ProjectState:
    state = store.load()
    if not state.candidate_profile.strip():
        raise ValueError("Candidate profile is required before drafting")
    eligible = [
        teacher
        for teacher in state.teachers
        if teacher.status == "shortlisted" and not teacher.issues
    ]
    for teacher in eligible:
        state.drafts[teacher.id] = provider.draft(
            state.candidate_profile,
            state.letter_template,
            teacher,
        )
    return store.save(state)


def reviewed_queue(state: ProjectState) -> list[tuple[Teacher, Draft]]:
    queue: list[tuple[Teacher, Draft]] = []
    for teacher in state.teachers:
        draft = state.drafts.get(teacher.id)
        if (
            teacher.status == "shortlisted"
            and not teacher.issues
            and draft is not None
            and draft.reviewed
        ):
            queue.append((teacher, draft))
    return queue
