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

- `apps/web`: Next.js + TypeScript web application.
- `apps/flutter`: Flutter client for mobile and desktop targets.
- `services/api`: Django REST API and domain services.
- `docs`: product requirements, architecture, and decision records.
- `infra`: local development and deployment configuration.

## Quick start

Requirements: Docker Engine with Compose plugin.

```bash
docker compose up --build
```

- Web: http://localhost:3000
- API health: http://localhost:8000/api/health/

The initial compose stack is a development foundation. Configure production secrets, object storage, TLS, backups, and monitoring before any public deployment.

## Development status

The repository is being established in phases. See [Product Requirements](docs/PRD.md), [Architecture](docs/ARCHITECTURE.md), and [Decision Log](docs/DECISIONS.md) for the agreed scope and constraints.

## License

No license has been selected yet. Until a license is added, all rights remain with the copyright holder.
