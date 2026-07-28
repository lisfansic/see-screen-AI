# see-screen-AI — Agent Instructions

Screen-capture AI analysis tool. Three-container system (capture → memory → web) that captures, analyzes, and surfaces desktop activity.

## Quick Reference

```bash
# Start
make up

# Test
make test

# Reset data
make clean-db

# Shell into containers
make shell-capture  # or shell-memory, shell-web
```

## Environment

Copy `.env.example` → `.env` and fill in `OPENAI_API_KEY`.

## Key Architecture

- **Capture**: Screen grab + 3-stage dedup (pHash → histogram → CLIP) → SQLite
- **Memory**: Poll pending events → VLM analysis → activity aggregation → summaries → BGE embeddings → Faiss index
- **Web**: FastAPI + Svelte 5 UI + Click CLI + LangChain ReAct agent
- **Shared**: LLM harness (caching, retry, circuit breaker, rate limiting, cost tracking) + DB schema + memory layer

## Docker Compose

`docker-compose.yml` defines three services with a shared named volume `shared_data`.
The `capture` service uses `network_mode: host` for X11 access.
