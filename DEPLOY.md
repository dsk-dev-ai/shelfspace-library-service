# Deploying ShelfSpace

ShelfSpace is a single FastAPI service backed by SQLite. SQLite is a real file
on disk, so production deployment needs a persistent volume for the database
file and a single app process writing to it (SQLite serializes writes safely
through `BEGIN IMMEDIATE`).

## Requirements

- Python 3.10+
- Dependencies pinned in `requirements.txt`

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Environment variables

| Variable | Default | Description |
| --- | --- | --- |
| `SHELFSPACE_STORAGE` | `sqlite` | Storage backend: `sqlite` or `memory` |
| `SHELFSPACE_DB` | `shelfspace.db` | SQLite database file path (ignored for `memory`) |
| `PORT` | `8000` | Port for the example production command |

For production, point `SHELFSPACE_DB` at a persistent directory, for example
`/var/lib/shelfspace/shelfspace.db`.

## Database migrations / schema setup

The schema is applied automatically at startup by `SqliteDatabase` using
`CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS`. There is no
separate migration command required.

To initialize an empty database before starting the server:

```bash
python3 -c "from sqlite_store import SqliteDatabase; SqliteDatabase('/var/lib/shelfspace/shelfspace.db')"
```

On first startup, an empty database is seeded with the 25-book catalogue.
Existing databases are left untouched. To reset local data, stop the service
and remove the database file.

Schema summary:

- `books (isbn PRIMARY KEY, title, author)`
- `copies (copy_id PRIMARY KEY, isbn -> books, is_available)`
- `loans (loan_id PRIMARY KEY, copy_id -> copies, borrower_name, due_date, returned)`
- unique partial index `idx_one_active_loan_per_copy` on `loans(copy_id) WHERE returned = 0`

## Start in production mode

```bash
export SHELFSPACE_STORAGE=sqlite
export SHELFSPACE_DB=/var/lib/shelfspace/shelfspace.db
uvicorn app:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
```

- Keep `--workers 1` for SQLite; the database handles concurrency safely, but
  one process avoids unnecessary write contention.
- Put a reverse proxy (nginx/Caddy) in front for TLS and request buffering.
- Structured JSON access logs go to stderr:
  `{"event": "http_request", "method": ..., "path": ..., "status_code": ..., "duration_ms": ...}`.
- Health check endpoint: `GET /health` returns `200` with
  `{"status": "healthy", "database": "ok", "cache_size": ...}` when SQLite is
  reachable, and `503` otherwise.
- Interactive API docs: `GET /docs` (OpenAPI JSON at `/openapi.json`).

Example production health check:

```bash
curl -fsS http://127.0.0.1:8000/health
```

## Run the test suite and CI

Locally (or on a fresh clone):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -v
```

GitHub Actions runs the same commands on every push and pull request via
`.github/workflows/ci.yml` using Python 3.10. Tests cover domain unit logic,
search ranking, LRU cache behavior, HTTP endpoints, SQLite persistence,
concurrency safety, bulk import deduplication, structured logging, and health
checks. Integration tests use temporary SQLite files and clean up via pytest's
`tmp_path` fixture.
