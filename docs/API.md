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

## Media assets

- `GET /assets/` — list assets owned by the account or attached to books the account can access.
- `POST /assets/` — upload a private asset using multipart form data. Fields: `file`, optional `book`, optional `chapter`, and `kind` (`image`, `audio`, `video`, `document`, `other`).
- `GET /assets/{id}/download/` — authenticated download/inline stream.
- `DELETE /assets/{id}/` — delete an asset if the account owns it or owns its book.

Uploads are limited to 100 MB and a controlled extension allowlist with file-signature checks. Assets are stored outside the public web root, use UUID-based storage names, expose a SHA-256 checksum, and support authenticated HTTP byte-range streaming for audio/video playback. Book collaborators can read attached assets; only owners/editors can upload and only the asset owner or book owner can delete. The local Compose stack persists uploads in a Docker volume.

## Planned contract areas

Comments/suggestions, live concurrent editing, rich drawing tools, autosave snapshots beyond the current revision markers, AI proposals/reports, export rendering, publishing, and commerce are not implemented yet. Do not treat these as available API capabilities until their contracts and tests are added.
