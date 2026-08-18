from __future__ import annotations

import argparse
import json
from pathlib import Path

import uvicorn

from .config import Settings
from .normalization import normalize_import
from .storage import StateStore
from .validation import validate_teachers
from .workflow import import_teachers


def _settings() -> Settings:
    return Settings.from_env()


def command_serve(args: argparse.Namespace) -> int:
    settings = _settings()
    uvicorn.run(
        "autotc.api:create_app",
        factory=True,
        host=args.host or settings.host,
        port=args.port or settings.port,
        reload=args.reload,
    )
    return 0


def command_import(args: argparse.Namespace) -> int:
    settings = _settings()
    payload = json.loads(Path(args.path).read_text(encoding="utf-8"))
    teachers = normalize_import(payload)
    state = import_teachers(StateStore(settings.data_dir), teachers, replace=not args.append)
    print(f"Imported {len(teachers)} record(s); project now has {len(state.teachers)}")
    return 0


def command_validate(_: argparse.Namespace) -> int:
    settings = _settings()
    store = StateStore(settings.data_dir)
    state = store.load()
    validate_teachers(state.teachers)
    store.save(state)
    issue_count = sum(bool(teacher.issues) for teacher in state.teachers)
    print(f"Validated {len(state.teachers)} record(s); {issue_count} need attention")
    return 0


def command_doctor(_: argparse.Namespace) -> int:
    settings = _settings()
    store = StateStore(settings.data_dir)
    state = store.load()
    print(f"Data directory: {settings.data_dir}")
    print(f"Teachers: {len(state.teachers)}")
    print(f"Model configured: {'yes' if settings.model_configured else 'no'}")
    print(f"SMTP configured: {'yes' if settings.smtp_configured else 'no'}")
    print(f"Live sending enabled: {'yes' if settings.send_enabled else 'no'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="autotc")
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve = subparsers.add_parser("serve", help="Start the local Web UI")
    serve.add_argument("--host")
    serve.add_argument("--port", type=int)
    serve.add_argument("--reload", action="store_true")
    serve.set_defaults(func=command_serve)

    importer = subparsers.add_parser("import-json", help="Import normalized teachers")
    importer.add_argument("path")
    importer.add_argument("--append", action="store_true")
    importer.set_defaults(func=command_import)

    validator = subparsers.add_parser("validate", help="Recheck teacher records")
    validator.set_defaults(func=command_validate)

    doctor = subparsers.add_parser("doctor", help="Show local readiness without secrets")
    doctor.set_defaults(func=command_doctor)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    raise SystemExit(args.func(args))


if __name__ == "__main__":
    main()
