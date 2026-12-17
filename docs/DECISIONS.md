# StoryLoom — Decision Log

Decisions below capture the agreed direction and initial engineering defaults.

| ID | Decision | Status |
|---|---|---|
| D-001 | Repository is `msalimimaram/StoryLoom`; work only on `main`; no PRs or additional branches. | Accepted |
| D-002 | Build toward the complete product vision, delivered incrementally and verifiably. | Accepted |
| D-003 | Web, mobile, and desktop clients are in scope. | Accepted |
| D-004 | Web uses Next.js/TypeScript; mobile and desktop use Flutter. | Accepted default |
| D-005 | Django/Python API with PostgreSQL is the initial backend baseline. | Accepted default |
| D-006 | Persian and English, including RTL/LTR, are foundational. | Accepted |
| D-007 | Independent accounts, private-by-default projects, explicit sharing/publication. | Accepted |
| D-008 | Solo and multi-author workflows are supported. | Accepted |
| D-009 | AI may propose but never silently apply changes. | Accepted |
| D-010 | AI strategy is open/local models, retrieval, curated knowledge graph, controlled evaluation and learning. No commercial AI API dependency. | Accepted |
| D-011 | Training/retrieval sources must be public-domain or licensed; no unauthorized copyrighted corpus. | Accepted |
| D-012 | Per-project device-only, trusted-server, or hybrid processing policy. Server inference requires informed consent. | Accepted |
| D-013 | Rich content uses schema-versioned structured JSON blocks. | Accepted |
| D-014 | Auto-sync target is 60 seconds when dirty; manual save remains available. | Accepted |
| D-015 | Snapshot interval is five minutes when content changed. | Accepted |
| D-016 | Immutable revisions, audit trail, conflict resolution, content hashes, and restore are required. | Accepted |
| D-017 | Export targets are Markdown, PDF, DOCX, and EPUB. | Accepted |
| D-018 | Initial writing workflow has nine configurable stages. | Accepted |
| D-019 | No sample/seed data by default. | Accepted |
| D-020 | Docker Compose is the local development baseline. | Accepted |
| D-021 | The repository currently has no selected license; do not imply an open-source license until chosen. | Open |
| D-022 | Production hosting, GPU capacity, storage, email, payments, and domain provider remain deployment decisions. | Open |
| D-023 | Exact CRDT/editor implementation is selected after a focused technical spike and compatibility review. | Open |
| D-024 | Payment provider, legal jurisdictions, tax, and marketplace policy require later product/legal decisions. | Open |
| D-025 | Server-side AI is opt-in per book, defaults to device-only, and only the book owner can change the processing policy. | Accepted |
| D-026 | Self-hosted AI inference uses an optional Ollama profile; model download is explicit and no commercial AI API is required. | Accepted |
| D-027 | AI output is persisted as a proposal/report; a proposal can alter a manuscript only after explicit acceptance against the unchanged source revision. | Accepted |
| D-028 | The initial local knowledge index is retrieval-only and accepts public-domain or licensed sources with provenance; no automatic self-training. | Accepted |
| D-029 | Discussion comments support owner/editor/commenter/reader role distinctions and one-level replies. | Accepted |
| D-030 | The first rich-content editor uses structured blocks, private media assets, KaTeX formulas, tabular tables, and JSON bar-chart previews. | Accepted |
| D-031 | Public free/paid/subscription publication metadata is separate from private book workspaces; content and media access are both entitlement-checked. | Accepted |
| D-032 | Paid checkout and payouts are not simulated; entitlements can be granted administratively until a payment provider and legal jurisdiction are selected. | Accepted |
| D-033 | The Flutter client stores session tokens and account-scoped recovery drafts using platform secure storage; this is device-at-rest protection, not end-to-end encryption. | Accepted |

## Operational constraints

No commercial AI API is required. Self-hosting and local inference still consume compute, storage, bandwidth, and power. Device-only inference may be unavailable or slower on constrained devices. A server cannot perform ordinary plaintext model inference over truly end-to-end encrypted manuscript content.

## Change process

When a decision changes, add a dated entry or update the relevant row with rationale and migration impact. Do not silently rewrite established product constraints.

