# StoryLoom API — Initial Contract

Base URL: `/api/`. All endpoints except health, registration, and token issuance require a JWT access token. The web client communicates through the same-origin Next.js gateway, which keeps JWTs in HttpOnly cookies.

## Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health/` | Service health |
| POST | `/auth/register/` | Create an account |
| POST | `/auth/token/` | Obtain access and refresh tokens |
| POST | `/auth/token/refresh/` | Rotate refresh token and issue a new access token |
| POST | `/auth/token/blacklist/` | Revoke a refresh token |
| GET | `/auth/me/` | Current account |

Registration accepts `username`, `email`, and `password`. Passwords are validated with Django's configured validators and stored using Django's password hashing.

## Books

- `GET /books/` — list books the user owns or has been explicitly added to.
- `POST /books/` — create a private book. The API creates the initial immutable revision and nine writing workflow stages.
- `GET /books/{id}/` — retrieve a book.
- `PATCH /books/{id}/` or `PUT /books/{id}/` — update metadata/document.
- `GET /books/{id}/integrity/` — verify the revision hash chain.

Every update must include `expected_revision`. A stale revision returns HTTP 409; clients must reload and reconcile rather than silently overwrite another writer's work.

Example document shape:

```json
{
  "schemaVersion": 1,
  "direction": "auto",
  "blocks": [
    { "id": "stable-id", "type": "paragraph", "text": "Draft text" }
  ]
}
```

## Revision history

- `GET /books/{id}/revisions/` — read immutable revision history.
- `POST /books/{id}/revisions/` — restore a previous revision as a new revision.

Restore payload:

```json
{
  "revision_id": "revision-uuid",
  "expected_revision": 4
}
```

The previous revision is never overwritten. The new revision links to the prior hash, and an audit event records the restoration. Revision history marks the initial document and subsequent content snapshots taken after five minutes of elapsed time; ordinary saves still produce immutable revisions.

## Chapters, notes, workflow, and collaboration

- `GET/POST /chapters/`, `GET/PATCH/PUT/DELETE /chapters/{id}/`
- `GET /chapters/{id}/revisions/` — chapter revision history.
- `GET /chapters/{id}/integrity/` — verify the chapter revision hash chain.
- `POST /chapters/{id}/revisions/` — restore a chapter revision as a new revision.
- `GET/POST /notes/`, `GET/PATCH/PUT/DELETE /notes/{id}/`
- `GET /workflow-stages/`, `GET/PATCH/PUT /workflow-stages/{id}/`
- `GET /books/{id}/members/` — list collaborators.
- `POST /books/{id}/members/` — add or update an existing account's role. Payload: `{"username":"writer","role":"editor"}`.
- `DELETE /books/{id}/members/{membership_id}/` — remove a collaborator.

Chapter updates require `expected_revision` and return HTTP 409 for stale writes. Chapter revisions are immutable and can be restored without rewriting history. Chapter writes require ownership or editor membership; readers can view but cannot edit. The book owner manages collaborator membership. Notes are private to the note owner and may optionally link to an accessible book/chapter. Workflow status and notes can be updated by the book owner or an editor.

## Security semantics

- Book list/detail querysets are tenant-scoped.
- Object-level permissions enforce collaborator roles.
- JWT access lifetime is short; refresh tokens rotate and are blacklisted after rotation.
- Anonymous requests have a baseline rate limit.
- The web API gateway uses same-origin checks for state-changing requests and HttpOnly, SameSite cookies.

## AI writing companion

Server-side AI is disabled by default per book. Only the book owner can set `ai_processing_policy` to `trusted_server` or `hybrid` through a revision-checked book update before sending manuscript text to the self-hosted AI runtime. The device-only policy is the default. The current `hybrid` option permits the self-hosted server path; on-device inference adapters are a later integration, so it should not yet be interpreted as automatic local-first failover.

- `POST /books/{id}/ai/suggest/` — create a stored suggestion proposal for a chapter. Payload: `{"chapter_id":"...","instruction":"..." }`.
- `POST /books/{id}/ai/analyze/` — create a structured analysis report. Payload scope is `chapter` or `book`; chapter scope requires `chapter_id`.
- `GET /books/{id}/ai/proposals/` — list pending and resolved proposals.
- `POST /books/{id}/ai/proposals/{proposal_id}/accept/` — explicitly apply a proposal if the source chapter revision is still current.
- `POST /books/{id}/ai/proposals/{proposal_id}/reject/` — reject a proposal without changing manuscript content.
- `GET /books/{id}/ai/reports/` — list persisted reports.
- `GET /books/{id}/ai/reports/compare/?first={report_id}&second={report_id}` — compare report sections.

AI suggestions are stored as pending proposals. No manuscript changes occur until an authorized user explicitly accepts a proposal. Acceptance checks the source revision and returns HTTP 409 if the chapter has changed. AI reports include source revision manifests so later reviews can identify which versions were analyzed.

The optional local AI profile uses Ollama and open-weight models on infrastructure controlled by the operator. It does not use a commercial AI API. Model downloads and inference require local storage, RAM/VRAM, CPU/GPU, and power. Retrieval uses a local FTS index of sources explicitly marked public-domain or licensed; the index is not a training pipeline. Do not ingest copyrighted books without permission.

## Book exports

- `POST /books/{id}/exports/` — render an immutable export artifact from the current book/chapter revisions. Payload: `{"format":"md|docx|pdf|epub"}`.
- `GET /books/{id}/exports/` — list previously generated artifacts and their source revision manifests.
- `GET /books/{id}/exports/{artifact_id}/download/` — authenticated private download.

Export artifacts record the book revision and each chapter revision used to render the output, plus a SHA-256 checksum. Markdown, DOCX, PDF, and EPUB renderers support text, tables, chart summaries, formulas, and available media. Images are embedded in DOCX/PDF/EPUB; audio/video are linked in EPUB and referenced by filename in DOCX/PDF. PDF uses an installed DejaVu font and Arabic shaping when available. Complex print layout and full RTL typography still require further validation.

## Public publishing and access

- `GET /books/{id}/publication/` — retrieve the publication settings associated with an owned/shared book.
- `POST /books/{id}/publish/` — publish a book with a unique URL slug, `access_type` (`free`, `paid`, `subscription`), `price_minor`, and three-letter currency code. Only the book owner can publish.
- `POST /books/{id}/unpublish/` — remove the public listing; existing publication metadata is retained.
- `GET /publications/` — discover listed publications.
- `GET /publications/{slug}/` — read a free publication, or view a limited preview for a paid/subscription publication.
- Entitlements can be granted and time-limited by an administrator in Django Admin. A valid entitlement unlocks paid content and its private media assets.

The public reader enforces access at both content and media-download boundaries. Paid/subscription checkout, payment processing, refunds, tax handling, and creator payouts are not connected yet; publication pricing and entitlement enforcement are the foundation for those integrations.

## Discussion comments

- `GET /comments/` — list comments in books the account can access.
- `POST /comments/` — add a book/chapter comment or reply. Payload: `{"book":"...","chapter":"...","parent":null,"body":"..." }`.
- `PATCH /comments/{id}/` — edit the comment body as its author or the book owner.
- `DELETE /comments/{id}/` — delete as its author or the book owner.
- `POST /comments/{id}/resolve/` — resolve a discussion as the book owner or an editor.

Editors and commenters can create comments; readers can view but not write. Replies must remain in the same chapter thread. Block-level anchoring is supported by the optional `block_id` field. Comment activity is recorded in the book audit trail.

## Media assets

- `GET /assets/` — list assets owned by the account or attached to books the account can access.
- `POST /assets/` — upload a private asset using multipart form data. Fields: `file`, optional `book`, optional `chapter`, and `kind` (`image`, `audio`, `video`, `document`, `other`).
- `GET /assets/{id}/download/` — authenticated download/inline stream.
- `DELETE /assets/{id}/` — delete an asset if the account owns it or owns its book.

Uploads are limited to 100 MB and a controlled extension allowlist with file-signature checks. Assets are stored outside the public web root, use UUID-based storage names, expose a SHA-256 checksum, and support authenticated HTTP byte-range streaming for audio/video playback. Book collaborators can read attached assets; only owners/editors can upload and only the asset owner or book owner can delete. The local Compose stack persists uploads in a Docker volume.

## Planned contract areas

Comments/suggestions, live concurrent editing, rich drawing tools, autosave snapshots beyond the current revision markers, AI proposals/reports, export rendering, publishing, and commerce are not implemented yet. Do not treat these as available API capabilities until their contracts and tests are added.
