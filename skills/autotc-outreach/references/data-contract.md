# Data Contract And Review States

AutoTC accepts a JSON array or an object containing a `teachers` array. A record has this shape:

```json
{
  "id": "stable-source-id",
  "name": "Required display name",
  "institution": "",
  "department": "",
  "title": "",
  "homepage": "https://...",
  "email": "",
  "research_summary": "Public research description with enough detail to assess fit",
  "source_url": "https://directory-or-profile-source"
}
```

`name` is required. Omit `id` only when the remaining source fields are stable; AutoTC then derives one. Unknown fields are retained in `extra`, but collectors should use the canonical names above.

## Validation

The same non-empty email on more than one record marks every owner as `duplicate_email`. Do not choose an owner automatically. A missing or syntactically invalid email, missing research summary, or missing both source URLs keeps a record in `needs_info` even when its fit score is high.

Do not infer an email from a naming convention. Add an address only when a public authoritative source clearly associates it with that person, and retain the source URL.

## Scores And States

- `0`: insufficient research information; status `needs_info`.
- `1-2`: low fit; status `filtered`. This is an archive, not physical deletion.
- `3-5`: eligible on fit. Status becomes `shortlisted` only after blocking data issues are resolved.
- `sent`: SMTP accepted the reviewed message. Dry-run preview does not mark a record sent.

Draft generation requires `shortlisted`. Delivery additionally requires a non-empty valid unique email and a draft whose `reviewed` flag is true.
