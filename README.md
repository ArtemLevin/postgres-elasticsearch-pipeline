# 🎬 Postgres → Elasticsearch ETL (Movies)

[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-336791)](https://www.postgresql.org/)
[![Elasticsearch](https://img.shields.io/badge/Elasticsearch-8.x-005571)](https://www.elastic.co/elasticsearch/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)](https://docs.docker.com/compose/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](#-license)

> **TL;DR**: This project ingests *movies* from **PostgreSQL** and indexes them into **Elasticsearch** via a small, resilient **ETL** service with batching, backoff and state persistence.

---

## Table of contents

- [Why this exists](#-why-this-exists)
- [Architecture](#-architecture)
- [Repository layout](#-repository-layout)
- [Data model](#-data-model)
- [Getting started](#-getting-started)
  - [1) Prerequisites](#1-prerequisites)
  - [2) Configuration](#2-configuration)
  - [3) Run with Docker Compose](#3-run-with-docker-compose)
  - [4) Run locally (no Docker)](#4-run-locally-no-docker)
  - [5) Seed sample data](#5-seed-sample-data)
- [Operations](#-operations)
  - [Health & logs](#health--logs)
  - [Verify indexed data](#verify-indexed-data)
- [Troubleshooting](#-troubleshooting)
- [Roadmap](#-roadmap)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🧭 Why this exists

Many search-backed applications need to continuously sync relational data into Elasticsearch. This repo demonstrates a minimal, production-friendly pattern:

- **Extract** from PostgreSQL using efficient, batched reads.
- **Transform** into a denormalized document better suited for search.
- **Load** into Elasticsearch with idempotent bulk indexing and retries.
- **Remember** progress using a simple state file so restarts resume where they left off.

---

## 🏗 Architecture

```mermaid
flowchart LR
  subgraph DB[PostgreSQL 15]
    T[(movies table)]
  end

  subgraph ETL[ETL Service]
    E[PostgresExtractor] -->|rows| X[DataTransformer]
    X -->|documents| L[ElasticsearchLoader]
    S[(StateManager<br/>last_id)] -.-> E
  end

  subgraph ES[Elasticsearch 8.x]
    I[(movies index)]
  end

  T -->|SQL| E
  L -->|bulk upsert| I
```

**Key components**

- `PostgresExtractor` — batched reads via `fetchmany(500)`.
- `DataTransformer` — flattens people lists and exposes `*_names` for search and aggregations.
- `ElasticsearchLoader` — bulk indexing with exponential backoff and connectivity checks.
- `StateManager` — JSON file to persist incremental cursor (`last_id`).

---

## 📁 Repository layout

```
.
├─ docker-compose.yaml         # Postgres + Elasticsearch + (ETL) wiring
├─ requirements.txt            # Base deps (see note below)
├─ etl/
│  ├─ main.py                  # Service entrypoint
│  ├─ etl_service.py           # Orchestration loop
│  ├─ postgres_extractor.py    # Extract
│  ├─ data_transformer.py      # Transform
│  ├─ elasticsearch_loader.py  # Load
│  ├─ state_manager.py         # State persistence
│  ├─ create_movies.py         # Create DB and table
│  ├─ fill_movies.py           # Seed fake movies (Faker)
│  └─ settings.py              # Settings (env-driven)
└─ logs/                       # (mounted volume) service logs & state
```

> **Heads-up on dependencies**  
> The original `requirements.txt` does not include several runtime libraries used in code (`elasticsearch`, `backoff`, `pydantic`). If you run locally, either install the missing packages manually or replace the file with the **complete** set shown below.

**Recommended `requirements.txt`**

```txt
# Runtime
psycopg2==2.9.10
elasticsearch==8.6.2
elastic-transport>=8.6.0
backoff==2.2.1
pydantic==2.9.2
Faker==35.0.0

# Utilities
python-dateutil==2.9.0.post0
six==1.17.0
typing_extensions==4.12.2
```

---

## 🧱 Data model

### PostgreSQL

The ETL expects a single table named `movies`:

```sql
CREATE TABLE IF NOT EXISTS movies (
    id UUID PRIMARY KEY,
    imdb_rating REAL,
    genres JSONB NOT NULL,       -- [{"id": "...","name": "Drama"}, ...]
    title VARCHAR(255) NOT NULL,
    description TEXT,
    directors JSONB NOT NULL,    -- [{"id": "...", "name": "..."}, ...]
    actors JSONB NOT NULL,       -- same shape
    writers JSONB NOT NULL       -- same shape
);
```

### Elasticsearch document

After transformation, each row becomes one document (fields shortened):

```json
{
  "id": "uuid",
  "imdb_rating": 8.6,
  "genres": [{"id": "...", "name": "Sci‑Fi"}],
  "title": "Example Title",
  "description": "…",
  "directors_names": ["Jane Doe"],
  "actors_names": ["John Doe", "…"],
  "writers_names": ["…"],
  "directors": [{ "id": "…", "name": "Jane Doe" }],
  "actors": [{ "id": "…", "name": "John Doe" }],
  "writers": [{ "id": "…", "name": "…" }]
}
```

> Tip: Consider configuring an index template with appropriate mappings (e.g., `keyword` for `*_names`, `text` + `keyword` multi-fields for `title` / `description`, numeric for `imdb_rating`).

---

## 🚀 Getting started

### 1) Prerequisites

- Docker & Docker Compose **or** Python 3.10+
- Make sure ports **5432** (Postgres) and **9200** (Elasticsearch) are free.

### 2) Configuration

Copy `.env.example` to `.env` and adjust as needed:

```bash
cp .env.example .env
```

Key variables:

- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_NAME`
- `ELASTIC_HOST` — e.g. `http://elasticsearch:9200` (inside Compose) or `http://localhost:9200` (local)
- `MOVIES_INDEX` — target ES index name (default: `movies`)
- `MOVIES_QUERY` — SQL used for incremental extraction (see note below)
- `STATE_FILE` — path to JSON file used by the ETL to store progress (default: `logs/state.json`)

> **Incremental extraction note**  
> The example flow uses a `last_id` state. With UUID primary keys you *can* compare lexicographically, but in practice a monotonic cursor is more robust (e.g., `updated_at` timestamp + tie-breaker on `id`). See **Roadmap** for ideas.

### 3) Run with Docker Compose

The compose file spins up Postgres, Elasticsearch, and the ETL service.

> **Important:** add a `Dockerfile` for the ETL service (a minimal example is below). Then:

```bash
docker compose up -d
docker compose logs -f etl
```

**Minimal `Dockerfile`**

```dockerfile
FROM python:3.11-slim
WORKDIR /app

# Install system deps (psycopg2)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY etl/ ./etl/
WORKDIR /app/etl

# Make 'etl' importable and persist logs/state
ENV PYTHONPATH=/app/etl
VOLUME ["/app/logs"]

CMD ["python", "main.py"]
```

### 4) Run locally (no Docker)

```bash
python -m venv .venv && source .venv/bin/activate     # or .\.venv\Scripts\activate on Windows
pip install -r requirements.txt
export $(cat .env | xargs)                             # or set env vars manually
python etl/main.py
```

### 5) Seed sample data

1. Ensure the DB exists and the table is created:

   ```bash
   python etl/create_movies.py
   ```

2. Generate and insert N fake movies (default 50):

   ```bash
   python etl/fill_movies.py
   ```

---

## 🛠 Operations

### Health & logs

- Compose defines healthchecks for both services.  
- ETL logs and the state file are mounted under `./logs` (host) → `/app/logs` (container).

### Verify indexed data

After a minute of processing, you should see documents in Elasticsearch:

```bash
# List indices
curl -s http://localhost:9200/_cat/indices?v

# Sample search
curl -s http://localhost:9200/$MOVIES_INDEX/_search \
  -H 'Content-Type: application/json' \
  -d '{"query":{"match":{"title":"The"}},"size":3}' | jq .
```

---

## 🧩 Troubleshooting

- **ConnectionError to Elasticsearch**  
  Wait for the ES healthcheck to pass. The loader uses exponential backoff and will retry.
- **`ModuleNotFoundError` when running locally**  
  Run from the repository root: `python etl/main.py` so relative imports resolve, or set `PYTHONPATH=/app/etl` in Docker.
- **No new rows processed**  
  Check your `MOVIES_QUERY` and `STATE_FILE`. Reset by removing `logs/state.json` (you will reindex from scratch).
- **`psycopg2` build errors**  
  Install system headers: `libpq-dev` (Debian/Ubuntu) or use the provided Dockerfile.

---

## 🗺 Roadmap

- Switch to timestamp-based incremental cursor (`updated_at`, `id`) for rock‑solid resume.
- Add index template + mappings and ILM for the `movies` index.
- Graceful shutdown & metrics (Prometheus) for the ETL loop.
- GitHub Actions CI (lint, type-check, smoke test against services).
- Replace simple JSON state with durable storage (S3/Redis) for distributed runs.

---

## 🤝 Contributing

PRs welcome! Please open an issue to discuss substantial changes first.

---

## 📜 License

This project is licensed under the **MIT License** — see [`LICENSE`](./LICENSE) for details.
