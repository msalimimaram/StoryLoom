# StoryLoom — Architecture

**Status:** Initial architecture baseline

## 1. System overview

StoryLoom is a modular, API-first system with independently deployable clients and services.

- **Web:** Next.js, React, TypeScript.
- **Mobile/Desktop:** Flutter, sharing domain contracts and API clients where practical.
- **API:** Django + Django REST Framework; Python domain services.
- **Data:** PostgreSQL as the transactional source of truth.
- **Media:** S3-compatible object storage in deployed environments.
- **Async work:** task queue and Redis introduced when asynchronous workloads require them.
- **Realtime:** WebSocket gateway for presence, comments, and collaboration.
- **AI:** isolated Python inference/orchestration service, with local model runtime and optional user-device inference.

## 2. Logical boundaries

1. Identity and access: accounts, sessions, workspaces, roles, permissions.
2. Library: books, metadata, taxonomy, lifecycle.
3. Authoring: schema-versioned rich documents and assets.
4. Revision system: immutable revisions, diffs, snapshots, restore, integrity hashes.
5. Collaboration: comments, suggestions, presence, concurrent editing.
6. Notes and research: linked knowledge objects and search.
7. AI orchestration: model routing, retrieval, prompt templates, policy checks, structured reports, approval workflow.
8. Publishing: export pipelines, publication editions, distribution metadata.
9. Commerce: products, entitlements, subscriptions, orders, payouts; isolated behind provider interfaces.
10. Operations: audit, telemetry, retention, backups, abuse controls.

Modules should begin in a modular monolith with clear domain boundaries. Split into services only when scale, security isolation, or operational ownership justifies the cost.

## 3. Rich document contract

Canonical book content is a versioned JSON document, not arbitrary HTML. Every document declares a schema version and contains typed blocks with stable IDs. Block types are extensible and validated server-side. Clients must preserve unknown optional blocks when possible to avoid destructive round-trips.

Example (illustrative contract):

```json
{
  "schemaVersion": 1,
  "direction": "auto",
  "blocks": [
    { "id": "stable-block-id", "type": "paragraph", "text": "..." },
    { "id": "stable-block-id-2", "type": "image", "assetId": "asset-id", "alt": "..." }
  ]
}
```

The example is a contract sketch, not a seeded book.

## 4. Persistence and synchronization

- Client writes to a local recovery buffer immediately.
- Server sync is attempted every 60 seconds only when dirty, plus explicit manual save and lifecycle-triggered flushes.
- Immutable revisions are recorded on accepted document saves. A revision is marked as a five-minute snapshot only when content changed and at least five minutes elapsed since the previous snapshot.
- Every accepted revision is immutable and records author, parent revision, timestamp, schema version, and content hash.
- Use optimistic concurrency with explicit conflict responses; do not silently overwrite.
- For simultaneous edits, integrate a vetted CRDT library/protocol and test offline merge behavior before enabling multi-user live editing.

## 5. AI and knowledge architecture

The AI gateway enforces project policy and routes tasks to:
- Local device inference where a supported model/runtime exists.
- Self-hosted inference on infrastructure controlled by the operator.
- Retrieval over licensed/public-domain sources and user-authorized project context.

Retrieval pipeline: query classification → permission-filtered retrieval → provenance/license filtering → reranking → bounded context assembly → model inference → schema validation → safety/privacy checks → proposed suggestions/report.

AI output is an immutable proposal. Applying it requires a user action and creates a new revision. Feedback may improve evaluation datasets only with explicit consent and review; no uncontrolled self-training.

Knowledge graph entities can represent characters, places, timelines, themes, sources, and relationships. User-private graph data remains tenant-scoped.

## 6. Privacy modes

- **Device-only:** manuscript content stays on the client; inference limited to local capability.
- **Trusted self-hosted processing:** content is sent to the configured StoryLoom server for inference after explicit project-level consent; server-side plaintext access is inherent to ordinary inference.
- **Hybrid:** user chooses processing policy per project/task.

Transport encryption, storage encryption, key management, backups, and access controls are separate controls. Do not label server-readable content end-to-end encrypted.

## 7. Security baseline

- Deny-by-default authorization and tenant-scoped querysets.
- Validate ownership and collaborator permissions on every object access.
- Secure password hashing, session/CSRF protections, rate limiting, and audit events.
- Secrets via environment/secret manager; never commit secrets.
- Restrictive CORS/hosts in production.
- Dependency pinning/lockfiles and automated vulnerability checks.
- Backups with tested restoration.
- Minimal permissions for CI workflows.

## 8. Deployment topology

Local development uses Docker Compose with PostgreSQL, Django API, and Next.js web. Production deployment is intentionally provider-neutral. Object storage, TLS termination, secrets, backups, metrics, tracing, and inference capacity must be configured before production.

## 9. Export pipeline

Exports operate on a stable document revision. A renderer transforms canonical blocks into intermediate layout representations and then to Markdown, DOCX, PDF, or EPUB. Export jobs record source revision, renderer version, options, and artifact checksum.

## 10. Evolution

API and document schemas are versioned. Migrations must be reversible where practical. Unknown rich-content blocks should not be dropped. Domain events and audit records should be append-oriented. Service boundaries remain internal until operational requirements justify independent deployment.
