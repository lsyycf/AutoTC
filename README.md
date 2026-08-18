# AutoTC

AutoTC is a local-first Web UI and Codex Skill for preparing small, reviewed academic outreach campaigns. An agent inspects the webpages supplied for the current project and writes a temporary, site-specific collector at runtime. The application then validates the resulting teacher data, scores fit, prepares personalized drafts, and queues only approved messages.

The repository contains no website-specific crawler, teacher list, resume, message history, credentials, or personal profile. Runtime data stays under `.autotc/`, which Git ignores.

## Start

Requirements: Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
autotc serve
```

Open `http://127.0.0.1:8765`. Keep the server bound to localhost unless you have separately secured it.

Install or point Codex at [`skills/autotc-outreach`](skills/autotc-outreach/SKILL.md), then use:

```text
Use $autotc-outreach to collect faculty from the source URLs in my local AutoTC project.
```

The agent inspects each current source, creates its collector inside `.autotc/scrapers/`, and imports the normalized JSON. No source website layout is built into this repository.

## Workflow

1. Add public faculty-directory URLs in **Sources**.
2. Ask the agent to collect and import teachers, or import conforming JSON yourself.
3. Add your own profile text and outreach template locally.
4. Run a 0-5 fit assessment. Scores 1-2 are archived, 0 is held for missing information, and 3-5 continue.
5. Resolve missing or duplicate email addresses and review every generated draft.
6. Export `.eml` previews. Enable SMTP only when the approved queue is ready.

Archived candidates remain in local state so an automated decision is reversible. AutoTC does not claim that randomized timing avoids spam detection; its 20-30 second default is only conservative pacing. Follow the recipient organization's rules, your mail provider's limits, and applicable law.

## Configuration

Copy `.env.example` to `.env`. Secrets are read only by the local backend and are never returned to the browser.

- `AUTOTC_API_BASE`, `AUTOTC_API_KEY`, `AUTOTC_SCORE_MODEL`, `AUTOTC_DRAFT_MODEL`: any endpoint implementing OpenAI-compatible chat completions.
- `AUTOTC_SMTP_*`: outbound mail settings.
- `AUTOTC_SEND_ENABLED`: must be `true` before live sending is possible.
- `AUTOTC_SEND_DELAY_MIN` / `MAX`: delay bounds between accepted messages.

The UI also provides a **Local mock** mode. It performs no network request and is intended for checking the workflow.

## Data contract

Import either a JSON array or an object with a `teachers` array. `name` is the only required field; `institution`, `department`, `title`, `homepage`, `email`, `research_summary`, and `source_url` are recommended. See [`examples/teachers.example.json`](examples/teachers.example.json).

## Safety checks

```powershell
autotc doctor
pytest
python scripts/privacy_check.py
```

Live model calls are initiated only from a clearly labeled live action. Live email requires all of the following: valid unique addresses, reviewed drafts, `AUTOTC_SEND_ENABLED=true`, and the confirmation phrase shown by the UI. Dry-run creates `.eml` files under `.autotc/outbox/` without opening an SMTP connection.
