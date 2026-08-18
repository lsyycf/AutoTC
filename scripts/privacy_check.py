from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PATH_PARTS = {"temp", "supplementary", "private", "uploads", ".autotc"}
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    re.compile(r"AIza[A-Za-z0-9_-]{20,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
]
EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)


def tracked_files() -> list[Path]:
    try:
        output = subprocess.check_output(
            ["git", "ls-files"],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        )
        return [ROOT / line for line in output.splitlines() if line]
    except (OSError, subprocess.CalledProcessError):
        return [
            path
            for path in ROOT.rglob("*")
            if path.is_file() and ".git" not in path.parts and ".venv" not in path.parts
        ]


def main() -> int:
    failures: list[str] = []
    files = tracked_files()
    for path in files:
        relative = path.relative_to(ROOT)
        lower_parts = {part.casefold() for part in relative.parts}
        if lower_parts.intersection(FORBIDDEN_PATH_PARTS):
            failures.append(f"runtime/private path is tracked: {relative}")
        if path.suffix.casefold() in {".pdf", ".docx", ".eml"}:
            failures.append(f"private document type is tracked: {relative}")
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                failures.append(f"secret-like token found: {relative}")
        for address in EMAIL_PATTERN.findall(text):
            if not address.casefold().endswith(("@example.com", "@example.org", "@example.edu")):
                failures.append(f"non-example email found: {relative}")
                break
        if re.search(r"[A-Za-z]:\\(?:Users|Project)\\", text):
            failures.append(f"absolute local path found: {relative}")

    if failures:
        print("Privacy check failed:")
        print("\n".join(f"- {failure}" for failure in sorted(set(failures))))
        return 1
    print(f"Privacy check passed for {len(files)} file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
