# Runtime Collection

Use this procedure only when the project contains one or more new faculty-directory sources.

## Inspect

For each source, determine from the current page:

- whether records are in server HTML, loaded by JavaScript, or returned by a public JSON endpoint;
- list/detail page relationships and the actual pagination or load-more behavior;
- selectors or structured fields for name, title, department, profile URL, research, and published professional email;
- canonical URLs and a stable record identifier when the site publishes one.

Prefer a normal HTTP parser for server-rendered pages and a browser for pages that require client rendering. Do not bypass authentication, challenges, or access restrictions. If access is blocked, report it and request a user-provided export rather than escalating collection techniques.

## Implement

Create one source-specific script beneath `.autotc/scrapers/`; this directory is runtime-private and Git ignored. The script should:

- identify itself with a reasonable user agent and pace requests conservatively;
- set timeouts, bound retries, and stop after repeated access failures;
- resolve relative links, deduplicate canonical profile URLs, and retain `source_url` provenance;
- extract only public professional data and preserve uncertain or absent fields as empty strings;
- write UTF-8 JSON matching [data-contract.md](data-contract.md).

Do not copy the runtime script into `src/`, `examples/`, or the Skill. A different source should trigger fresh inspection rather than accumulating a permanent catalog of website layouts.

## Verify

Check a small sample against the rendered source before accepting the complete output. Confirm record count, name/profile pairing, email ownership, pagination coverage, and absence of navigation or administrative staff when the user's scope excludes them. Then import and validate:

```powershell
autotc import-json .autotc/import/teachers.json
autotc validate
```

Keep the raw response cache, collector, and normalized output under `.autotc/`.
