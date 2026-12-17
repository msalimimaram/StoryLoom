# StoryLoom Local Development and AI Runtime

## Requirements

- Docker Engine and Docker Compose plugin.
- At least 8 GB RAM for the web/API stack; more memory is recommended when running a local language model.
- Free disk space for PostgreSQL, media, model weights, and generated exports.

## Standard development stack

1. Copy `.env.example` to `.env`.
2. Replace development credentials before sharing the environment.
3. Start the core services:

```bash
docker compose up --build
```

- Web application: http://localhost:3000
- API health: http://localhost:8000/api/health/
- Django admin: http://localhost:8000/admin/

The default stack does not start the AI model runtime. Books default to device-only AI processing policy, so manuscript text is not sent to the server AI service unless the owner explicitly changes the policy.

## Optional self-hosted AI runtime

Start the local AI profile:

```bash
docker compose --profile ai up --build
```

Download the configured model into the local Ollama volume (the first download requires internet access):

```bash
docker compose exec ollama ollama pull qwen3:4b
```

The AI service communicates with Ollama over the private Compose network. Ollama's management port is bound to loopback only. The AI API is not published as a host port.

The default model runs on CPU unless the deployment is configured for GPU access. CPU inference can be slow; model weights require several gigabytes of storage and adequate RAM. A GPU is optional, not silently assumed. To use another compatible model, set `OLLAMA_MODEL` in `.env` and pull that exact model.

For each book, the owner can select:
- **Device only:** server-side AI endpoints reject requests. A client-side inference adapter is not yet integrated.
- **Trusted server:** manuscript content is sent to the operator-controlled StoryLoom AI service for inference.
- **Hybrid:** currently permits the same self-hosted server path; device-first fallback is a future integration.

AI suggestions are stored as proposals. They never alter the manuscript until an authorized user explicitly accepts the proposal, and acceptance fails if the source chapter revision changed.

## Licensed knowledge ingestion

Place source files in the local `knowledge-imports/` directory. This directory is mounted read-only into the AI container and is not committed to Git.

```bash
docker compose exec ai python -m app.ingest --file /imports/approved-source.txt --title "Source title" --author "Author" --license public_domain --attribution "Public domain source"
```

The ingestion command accepts only `public_domain` or `licensed` labels and records source attribution. The operator is responsible for verifying rights before import. Do not ingest copyrighted books without permission. The current retrieval index is local FTS search; it is not an automatic model-training pipeline.

## Data and backups

- PostgreSQL data is stored in the `postgres_data` volume.
- Ollama model weights are stored in `ollama_data`.
- AI knowledge index is stored in `ai_knowledge`.
- Uploaded media and exports are stored in the API media volume.

Back up the database and media volumes together. Test restoration regularly. A volume is not a backup.

## Production warning

The Compose defaults are for local development only. Before public deployment, configure unique secrets, HTTPS, secure cookie settings, restricted hosts/origins, managed backups, object storage, monitoring, rate limits, email delivery, malware scanning, retention/deletion policies, and a tested recovery process. Payment processing and legal/tax requirements require a jurisdiction and provider decision.
