from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import Settings
from .mailer import run_send_queue
from .materials import ALLOWED_SUFFIXES, MAX_UPLOAD_BYTES, extract_text, safe_filename
from .models import Draft, Material, Teacher, utc_now
from .normalization import normalize_import
from .providers import ProviderError, build_provider
from .storage import StateStore
from .validation import validate_teachers
from .workflow import generate_drafts, import_teachers, reviewed_queue, score_teachers


class SourcePayload(BaseModel):
    sources: list[str]


class TextPayload(BaseModel):
    candidate_profile: str = ""
    letter_template: str = ""


class ImportPayload(BaseModel):
    teachers: list[dict[str, Any]]
    replace: bool = True


class RunPayload(BaseModel):
    mode: Literal["mock", "live"] = "mock"
    confirm_cost: bool = False


class TeacherPatch(BaseModel):
    name: str | None = None
    institution: str | None = None
    department: str | None = None
    title: str | None = None
    homepage: str | None = None
    email: str | None = None
    research_summary: str | None = None
    source_url: str | None = None
    status: Literal["active", "needs_info", "shortlisted", "filtered"] | None = None


class DraftPatch(BaseModel):
    subject: str
    body: str
    reviewed: bool = False


class SendPayload(BaseModel):
    mode: Literal["dry_run", "live"] = "dry_run"
    confirmation: str = ""


class AttachPatch(BaseModel):
    attach_to_email: bool


def _find_teacher(teachers: list[Teacher], teacher_id: str) -> Teacher:
    for teacher in teachers:
        if teacher.id == teacher_id:
            return teacher
    raise HTTPException(status_code=404, detail="Teacher not found")


def _public_state(store: StateStore) -> dict[str, Any]:
    state = store.load()
    data = state.model_dump(mode="json")
    data["summary"] = {
        "teachers": len(state.teachers),
        "shortlisted": sum(t.status == "shortlisted" for t in state.teachers),
        "needs_info": sum(t.status == "needs_info" for t in state.teachers),
        "filtered": sum(t.status == "filtered" for t in state.teachers),
        "drafts": len(state.drafts),
        "reviewed": sum(d.reviewed for d in state.drafts.values()),
        "queued": len(reviewed_queue(state)),
    }
    return data


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or Settings.from_env()
    store = StateStore(resolved_settings.data_dir)
    app = FastAPI(title="AutoTC", version="0.1.0", docs_url="/api/docs")
    app.state.settings = resolved_settings
    app.state.store = store
    app.state.send_lock = threading.Lock()
    static_dir = Path(__file__).with_name("static")

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        return resolved_settings.public_status()

    @app.get("/api/state")
    def get_state() -> dict[str, Any]:
        return _public_state(store)

    @app.put("/api/sources")
    def put_sources(payload: SourcePayload) -> dict[str, Any]:
        cleaned: list[str] = []
        for source in payload.sources:
            value = source.strip()
            parsed = urlparse(value)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise HTTPException(status_code=422, detail=f"Invalid source URL: {value}")
            if value not in cleaned:
                cleaned.append(value)
        state = store.load()
        state.sources = cleaned
        store.save(state)
        return _public_state(store)

    @app.put("/api/text")
    def put_text(payload: TextPayload) -> dict[str, Any]:
        state = store.load()
        state.candidate_profile = payload.candidate_profile.strip()
        state.letter_template = payload.letter_template.strip()
        store.save(state)
        return _public_state(store)

    @app.post("/api/materials/{kind}")
    async def upload_material(
        kind: Literal["profile", "template", "attachment"],
        file: UploadFile = File(...),
    ) -> dict[str, Any]:
        original_name = safe_filename(file.filename or "upload.bin")
        suffix = Path(original_name).suffix.casefold()
        if suffix not in ALLOWED_SUFFIXES:
            raise HTTPException(status_code=415, detail="Use PDF, DOCX, TXT, or Markdown")
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File exceeds 15 MB")

        material = Material(
            name=original_name,
            kind=kind,
            relative_path="",
            attach_to_email=kind in {"profile", "attachment"},
            size=len(content),
        )
        relative_path = Path("uploads") / f"{material.id}-{original_name}"
        material.relative_path = relative_path.as_posix()
        destination = store.data_dir / relative_path
        destination.write_bytes(content)

        state = store.load()
        if kind in {"profile", "template"}:
            try:
                extracted = extract_text(destination).strip()
            except Exception as exc:
                destination.unlink(missing_ok=True)
                raise HTTPException(status_code=422, detail="Text extraction failed") from exc
            if kind == "profile":
                state.candidate_profile = extracted
            else:
                state.letter_template = extracted
        state.materials.append(material)
        store.save(state)
        return _public_state(store)

    @app.patch("/api/materials/{material_id}")
    def patch_material(material_id: str, payload: AttachPatch) -> dict[str, Any]:
        state = store.load()
        material = next((item for item in state.materials if item.id == material_id), None)
        if material is None:
            raise HTTPException(status_code=404, detail="Material not found")
        material.attach_to_email = payload.attach_to_email
        store.save(state)
        return _public_state(store)

    @app.delete("/api/materials/{material_id}")
    def delete_material(material_id: str) -> dict[str, Any]:
        state = store.load()
        material = next((item for item in state.materials if item.id == material_id), None)
        if material is None:
            raise HTTPException(status_code=404, detail="Material not found")
        path = (store.data_dir / material.relative_path).resolve()
        if store.data_dir.resolve() in path.parents:
            path.unlink(missing_ok=True)
        state.materials = [item for item in state.materials if item.id != material_id]
        store.save(state)
        return _public_state(store)

    @app.post("/api/teachers/import")
    def import_teacher_records(payload: ImportPayload) -> dict[str, Any]:
        try:
            teachers = normalize_import({"teachers": payload.teachers})
            import_teachers(store, teachers, replace=payload.replace)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _public_state(store)

    @app.patch("/api/teachers/{teacher_id}")
    def patch_teacher(teacher_id: str, payload: TeacherPatch) -> dict[str, Any]:
        state = store.load()
        teacher = _find_teacher(state.teachers, teacher_id)
        changes = payload.model_dump(exclude_none=True)
        if "name" in changes and not changes["name"].strip():
            raise HTTPException(status_code=422, detail="Teacher name cannot be empty")
        for field, value in changes.items():
            setattr(teacher, field, value.strip() if isinstance(value, str) else value)
        teacher.updated_at = utc_now()
        validate_teachers(state.teachers)
        store.save(state)
        return _public_state(store)

    @app.post("/api/teachers/validate")
    def revalidate() -> dict[str, Any]:
        state = store.load()
        validate_teachers(state.teachers)
        store.save(state)
        return _public_state(store)

    @app.post("/api/score")
    def run_score(payload: RunPayload) -> dict[str, Any]:
        if payload.mode == "live" and not payload.confirm_cost:
            raise HTTPException(status_code=409, detail="Confirm the live model cost first")
        try:
            provider = build_provider(resolved_settings, payload.mode)
            score_teachers(store, provider)
        except (ValueError, ProviderError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _public_state(store)

    @app.post("/api/drafts/generate")
    def run_drafts(payload: RunPayload) -> dict[str, Any]:
        if payload.mode == "live" and not payload.confirm_cost:
            raise HTTPException(status_code=409, detail="Confirm the live model cost first")
        try:
            provider = build_provider(resolved_settings, payload.mode)
            generate_drafts(store, provider)
        except (ValueError, ProviderError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _public_state(store)

    @app.patch("/api/drafts/{teacher_id}")
    def patch_draft(teacher_id: str, payload: DraftPatch) -> dict[str, Any]:
        state = store.load()
        if teacher_id not in state.drafts:
            raise HTTPException(status_code=404, detail="Draft not found")
        state.drafts[teacher_id] = Draft(
            teacher_id=teacher_id,
            subject=payload.subject.strip(),
            body=payload.body.strip(),
            reviewed=payload.reviewed,
            provider=state.drafts[teacher_id].provider,
        )
        store.save(state)
        return _public_state(store)

    def _send_worker(dry_run: bool) -> None:
        try:
            run_send_queue(resolved_settings, store, dry_run=dry_run)
            state = store.load()
            state.active_job = {
                **(state.active_job or {}),
                "status": "complete",
                "finished_at": utc_now(),
            }
            store.save(state)
        except Exception as exc:
            state = store.load()
            state.active_job = {
                **(state.active_job or {}),
                "status": "failed",
                "error": str(exc),
                "finished_at": utc_now(),
            }
            store.save(state)
        finally:
            app.state.send_lock.release()

    @app.post("/api/send")
    def send(payload: SendPayload) -> dict[str, Any]:
        dry_run = payload.mode == "dry_run"
        if not dry_run and payload.confirmation != "SEND REVIEWED EMAILS":
            raise HTTPException(status_code=409, detail="Live-send confirmation did not match")
        if not reviewed_queue(store.load()):
            raise HTTPException(status_code=422, detail="No reviewed, eligible drafts are queued")
        if not app.state.send_lock.acquire(blocking=False):
            raise HTTPException(status_code=409, detail="A send job is already running")
        state = store.load()
        state.active_job = {
            "id": utc_now().replace(":", "").replace("+", ""),
            "mode": payload.mode,
            "status": "running",
            "started_at": utc_now(),
        }
        store.save(state)
        thread = threading.Thread(target=_send_worker, args=(dry_run,), daemon=True)
        thread.start()
        return _public_state(store)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    return app
