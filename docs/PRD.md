# StoryLoom — Product Requirements Document

**Status:** Approved product direction; implementation baseline  
**Product:** StoryLoom  
**Repository:** `msalimimaram/StoryLoom`

## 1. Vision

StoryLoom is a complete creative workspace for writers and creators: from the first idea through research, outlining, drafting, revision, production, distribution, and monetization. It is not merely a text editor.

## 2. Audiences and account model

- Independent authors and creators.
- Co-authors, editors, illustrators, reviewers, and publishing teams.
- Readers and buyers of public or paid works.
- Platform operators and workspace administrators.

Every person has an independent account. Private projects are accessible only to their owners and explicitly authorized collaborators. Public, shared, and paid access is governed by explicit publication and entitlement rules.

## 3. Supported clients and languages

- Web application.
- Mobile and desktop applications using a shared Flutter client.
- Persian and English from the beginning, including RTL/LTR layout, locale-aware typography, and language-specific metadata.

## 4. Authoring model

A workspace may contain multiple books. Each book contains parts, chapters, sections, notes, research, assets, and workflow state. Authors can create and reorder chapters and write them in any order.

The book editor must support a schema-versioned rich document model with extensible blocks, including:
- Paragraphs, headings, lists, quotes, footnotes, and references.
- Images, illustrations, drawings, and freeform visual elements.
- Tables, charts, diagrams, and mathematical formulae.
- Audio, video, captions, and embedded media.
- Metadata and layout controls needed for print and digital publishing.

The authoring experience must support both prose-first and visually rich books.

## 5. Writing workflow

The initial workflow stages are:
1. Ideation
2. Story/Book concept
3. Character development
4. World building
5. Plot development
6. Chapter planning
7. Drafting
8. Review
9. Editing and final production

Stages are guidance, not a rigid gate. Authors may skip, revisit, or reorder work.

## 6. Notes, research, and discovery

- Standalone notes and notes linked to a book, chapter, section, character, or research item.
- Search across book content and metadata.
- Tags, backlinks, references, and idea inbox.
- Track unresolved questions and continuity facts.

## 7. AI writing companion

AI is an assistant, not an autonomous author. It may propose, complete, explain, critique, summarize, and analyze. It must never modify canonical content without explicit user approval.

Analysis scopes include selected passage, section, chapter, and whole book. Reports should be structured, timestamped, version-aware, persistable, and comparable over time. Analysis dimensions include continuity, contradictions, character consistency, pacing, clarity, style, strengths, and actionable opportunities.

The AI stack should prioritize self-hosted/open-weight models, local inference where feasible, retrieval-augmented generation, a curated knowledge graph, and controlled evaluation/fine-tuning. Use public-domain or appropriately licensed corpora only. Do not ingest copyrighted works without permission. Do not silently use private user manuscripts for shared model training.

No commercial AI API is a product requirement. Actual hosting, compute, storage, power, and bandwidth may still incur costs. Model capability and availability must degrade gracefully on low-resource devices.

## 8. Collaboration

Support solo writing and configurable multi-person workflows. Collaboration includes roles, granular permissions, comments, suggestions, presence, and conflict-aware editing. Concurrent editing should use a proven CRDT/OT approach rather than last-write-wins document replacement.

## 9. Persistence, history, and integrity

- Local draft protection and recovery.
- Automatic server synchronization approximately every 60 seconds when there are unsynced changes.
- Manual save is always available.
- Snapshot every five minutes only when content changed.
- Immutable revisions, meaningful diffs, restore, audit events, and conflict resolution.
- Cryptographic content hashes and a verifiable revision chain as tamper-evidence, not as a substitute for encryption or backups.
- Explicit retention and backup policies.

## 10. Privacy and security

Use a per-project processing policy. Prefer on-device analysis for highly sensitive manuscripts. Server-side AI processing requires clear disclosure and consent because the server must access plaintext for ordinary inference. True end-to-end encryption and server-side plaintext analysis cannot both be promised for the same content without specialized confidential-computing designs.

Encrypt transport and stored sensitive data, enforce tenant isolation, least privilege, secure sessions, audit sensitive operations, and provide export and deletion workflows.

## 11. Publishing and monetization

Export requirements: Markdown, PDF, DOCX, and EPUB. Publishing capabilities should support public/free works, paid books, subscriptions, feature entitlements, team workspaces, marketplace/revenue share, and optional publishing services. Payments, tax, consumer protection, and regional availability require jurisdiction-specific review before launch.

## 12. Non-functional requirements

- Strong tenant isolation and authorization at every data boundary.
- Accessible, responsive, keyboard-friendly interfaces.
- RTL and LTR correctness.
- Versioned APIs and document schemas.
- Observable services, automated tests, backup/restore drills, and secure configuration.
- Containerized local development.
- No sample/seed content is to be bundled by default.

## 13. Delivery strategy

The product vision is the complete product, not a reduced MVP. Delivery will still be incremental and testable: platform foundation, identity and workspaces, structured authoring, persistence/history, collaboration, AI, publishing, commerce, and operational hardening. No phase should claim capabilities that have not been implemented and tested.
