# StoryLoom Intelligence

A private, self-hostable AI orchestration service. It talks only to an Ollama runtime on the Compose network; it does not depend on a commercial AI API.

## Start the optional local AI profile

```bash
docker compose --profile ai up --build
docker compose exec ollama ollama pull qwen3:4b
```

Set `OLLAMA_MODEL` in `.env` to a model available in the local Ollama runtime. Model downloads are intentionally not automatic. Model size, latency, and quality depend on available RAM/VRAM and hardware; CPU inference may be slow.

The AI service is internal to the Compose network and is not published as a host port. Django is the intended authenticated gateway.

## Endpoints

- `GET /health`
- `POST /v1/suggest`
- `POST /v1/analyze`
- `GET /v1/knowledge/search?q=...`

Manuscript content is treated as untrusted input. The model is instructed to return proposals and reports, not to apply edits.

## Knowledge ingestion

Only ingest sources that are public-domain, CC0, CC-BY, or explicitly licensed for this use. The CLI requires source title, author, license, attribution, and source URL:

```bash
docker compose exec ai python -m app.ingest \
  --file /imports/source.txt \
  --title "Source title" \
  --author "Author name" \
  --license public_domain \
  --attribution "Public domain source" \
  --source-url "https://example.invalid/source"
```

The example URL is a placeholder, not a real source. Place approved source files in the local `knowledge-imports/` directory; it is mounted read-only and is not committed to the repository. The knowledge index is retrieval-only; it does not train or fine-tune the model. User manuscripts are never added to this corpus by the service.
