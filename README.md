# StoryLoom

**A multilingual, privacy-aware creative publishing studio.**

StoryLoom is designed as a complete environment for planning, authoring, reviewing, collaborating on, and publishing rich books. It supports Persian and English, structured book content, multimodal blocks, revision history, collaboration, and an opt-in AI writing companion.

## Product principles

- The author remains in control: AI suggestions are never applied without explicit approval.
- Private work is private by default; sharing and publication are explicit.
- Rich books are structured documents, not plain-text files.
- Revision history and provenance are first-class product capabilities.
- AI uses locally deployable open models and licensed/public-domain knowledge sources; no commercial AI API is required by the architecture.
- Accessibility, localization, and right-to-left writing are foundational.

## Repository layout

- `apps/web`: Next.js + TypeScript web application and same-origin API gateway.
- `apps/flutter`: Flutter client for mobile and desktop targets.
- `services/api`: Django REST API and domain services.
- `docs`: product requirements, architecture, API contracts, and decision records.
- `infra`: local development and deployment configuration.

## Quick start

Requirements: Docker Engine with Docker Compose plugin.

1. Copy `.env.example` to `.env`.
2. Keep the example credentials only for local development. Set strong secrets before any shared environment.
3. Start the stack:

```bash
docker compose up --build
```

- Web: http://localhost:3000
- API health: http://localhost:8000/api/health/

The local stack runs PostgreSQL, Django, and Next.js. The web client uses a same-origin Next.js API gateway; JWTs are stored in HttpOnly cookies and are not exposed to browser JavaScript.

## Current implementation

Implemented foundations:
- Account registration, JWT sign-in/refresh/blacklisting, and current-user endpoint.
- Private-by-default book API with owner and collaborator-aware query boundaries.
- Structured chapter documents and chapter access checks.
- Standalone and book-linked personal notes.
- Nine default writing workflow stages for each newly created book.
- Immutable book and chapter revisions, hash chaining, optimistic concurrency checks, revision restore, and five-minute changed-content snapshot markers.
- Owner-managed collaborator roles, commenter/read-only permissions, and threaded chapter discussions with resolution.
- Structured chapter editor with paragraphs, headings, quotes, tables, bar charts, LaTeX formulas, drawing canvas, image/audio/video blocks, immediate account-scoped browser recovery drafts, and 60-second dirty-only server autosave.
- Authenticated private media upload/download for images, audio, video, and documents, with size/type checks and SHA-256 checksums.
- Optional self-hosted StoryLoom Intelligence service with per-book server-processing consent, structured suggestions, analysis reports, report comparison, and explicit proposal acceptance.
- Bilingual web workspace with JWT session gateway, book library, writing workflow, notes, collaborators, AI privacy controls, and export/publishing controls.
- Flutter mobile/desktop client with secure JWT storage, book/chapter management, a structured text editor, local encrypted drafts, 60-second dirty-only autosave, and revision-conflict protection.
- Public book discovery and reader pages, free-publication access, paid/subscription gating, and admin-managed entitlements.
- Private, revision-manifested exports to Markdown, DOCX, PDF, and EPUB.

See [API contracts](docs/API.md), [Rich Content Contract](docs/RICH_CONTENT.md), [Local Development and AI Runbook](docs/DEVELOPMENT.md), [Product Requirements](docs/PRD.md), [Architecture](docs/ARCHITECTURE.md), and [Decision Log](docs/DECISIONS.md).

## Important limitations

This is an actively developed foundation, not a production-ready publishing platform yet. Advanced vector drawing and print-layout controls, real-time CRDT collaboration, on-device AI inference, model/hardware tuning, payment checkout, refunds, creator payouts, email verification, password recovery, and production deployment hardening remain future implementation work. The development Docker configuration is not suitable for public production use as-is.

No license has been selected yet. Until a license is added, all rights remain with the copyright holder.
