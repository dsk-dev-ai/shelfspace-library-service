# ShelfSpace — Library Lending Service, REST API & SQLite Persistence

[![CI](https://github.com/dsk-dev-ai/shelfspace-library-service/actions/workflows/ci.yml/badge.svg)](https://github.com/dsk-dev-ai/shelfspace-library-service/actions/workflows/ci.yml)

A layered library lending system built across four milestones:

- **Week 1:** domain models, in-memory repositories, and business rules.
- **Week 2:** FastAPI REST API with relevance-ranked search and API tests.
- **Week 3:** SQLite persistence, an LRU search cache with invalidation, and
  concurrent checkout safety.
- **Week 4:** GitHub Actions CI, bulk import with O(1) set deduplication,
  structured request logging, health checks, and deployment docs.

## Module layout

| File | Responsibility |
| --- | --- |
| `models.py` | Dataclasses `Book`, `Copy`, and `Loan` |
| `store.py` | In-memory `BookRepository` and `LoanRepository` |
| `sqlite_store.py` | SQLite schema, `SqliteDatabase`, and SQLite repositories |
| `cache.py` | Hand-written `LRUCache` using `OrderedDict` |
| `library_service.py` | `LibraryService` rules, search scoring, cache, transactions |
| `app.py` | FastAPI endpoints, request models, exception handlers |
| `seed_data.py` | 25-book catalogue and `build_library()` storage selector |
| `demo.py` | Week 1 in-memory walkthrough |
| `api_demo.py` | Week 2 REST API walkthrough |
| `sqlite_demo.py` | Week 3 SQLite, cache, and concurrency walkthrough |
| `week4_demo.py` | Week 4 health, search cache, bulk import, and checkout walkthrough |
| `DEPLOY.md` | Environment variables, schema setup, production start, CI/test instructions |
| `.github/workflows/ci.yml` | GitHub Actions workflow running the full test suite on push/PR |
| `tests/test_library_service.py` | Week 1 unit tests |
| `tests/test_search.py` | Search scoring and ranking unit tests |
| `tests/test_cache.py` | LRU eviction and cache statistics unit tests |
| `tests/test_api.py` | API tests with FastAPI `TestClient` |
| `tests/test_sqlite_integration.py` | Real temporary SQLite file integration, cache-counting, and race tests |
| `tests/test_week4.py` | Bulk import dedup/performance, health, and structured logging tests |

Repositories keep storage dumb; business rules live in `LibraryService`. The
API translates HTTP payloads to service calls and maps domain exceptions to
status codes. Switching storage requires no changes to `LibraryService`.

## Persistence layer

`sqlite_store.py` creates this schema at startup:

- `books (isbn PK, title, author)`
- `copies (copy_id PK, isbn FK -> books, is_available CHECK 0/1)`
- `loans (loan_id PK, copy_id FK -> copies, borrower_name, due_date, returned CHECK 0/1)`
- unique partial index `idx_one_active_loan_per_copy` on `loans(copy_id) WHERE returned = 0`

`SqliteBookRepository` and `SqliteLoanRepository` implement the same methods as
the in-memory repositories (`add`, `get`, `list`, `add_copy`, `update_copy`,
`get_copy`, `list_copies`, `update_loan`, `transaction`). SQLite connections
use `PRAGMA foreign_keys = ON` and `PRAGMA busy_timeout = 5000`.

Select the backend with environment variables:

```bash
# SQLite is the default
SHELFSPACE_STORAGE=sqlite SHELFSPACE_DB=shelfspace.db uvicorn app:app --reload

# In-memory for fast tests or demos
SHELFSPACE_STORAGE=memory uvicorn app:app --reload
```

In Python:

```python
from seed_data import build_library

service = build_library(storage="sqlite", db_path="library.db")
```

## Search cache

`LRUCache(max_size)` is a dict plus `collections.OrderedDict`:

- `get()` promotes the key with `move_to_end`.
- `put()` evicts with `popitem(last=False)` when full.
- `clear()` invalidates the whole cache on every successful checkout/return.
- `stats()` reports `hits`, `misses`, `evictions`, `invalidations`, `size`,
  `max_size`.

`LibraryService.search_books(query)` caches the ranked top-10 result list by
normalised query string. Repeated identical searches do not hit the repository.
Scoring stays case-insensitive: `+10` exact title, `+5` title contains query,
`+3` author contains query, sorted descending.

## Concurrency safeguard

`LibraryService.checkout()` and `return_copy()` run inside the book
repository's `transaction()` context:

- SQLite executes `BEGIN IMMEDIATE`, so two concurrent checkouts cannot both
  read the last available copy before either writes.
- A unique partial index on active loans is a database-level backstop against
  two active loans for the same copy.
- The in-memory repository uses a `threading.RLock`.

A race test starts two threads at a barrier against a real SQLite file with one
copy left and asserts exactly one success and one `NoCopyAvailableError`.

## REST API

Start the server:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Interactive docs: `http://127.0.0.1:8000/docs`

| Method | Endpoint | Description | Errors |
| --- | --- | --- | --- |
| `GET` | `/books?page=1&page_size=10` | Paginated catalogue with available copy counts | `422` invalid pagination |
| `GET` | `/books/search?q=python` | Top 10 books ranked by relevance score | `422` missing/empty query |
| `POST` | `/checkout` | Check out an available copy | `409` no copy available |
| `POST` | `/return/{loan_id}` | Return a loan and free its copy | `404` unknown loan, `409` already returned |
| `GET` | `/loans/{loan_id}` | Fetch a loan by ID | `404` unknown loan |
| `GET` | `/stats` | Search cache hit/miss/invalidation counters | — |
| `GET` | `/health` | Database connectivity and cache size | `503` database unreachable |
| `POST` | `/books/import` | Bulk-add books with ISBN deduplication | `422` invalid payload |

Bulk import example (also accepts `{"books": [...]}`):

```bash
curl -X POST "http://127.0.0.1:8000/books/import" \
  -H "Content-Type: application/json" \
  -d '[
    {"title": "Bulk Book 0", "author": "Author 0", "isbn": "9990000000000"},
    {"title": "Duplicate", "author": "Author 0", "isbn": "9990000000000"}
  ]'
```

Response: `{"added": 1, "skipped": 1, "total": 2}`. Existing ISBNs and
duplicates within the same payload are skipped using a `set` of seen ISBNs, and
the entire import runs in one transaction.

Week 4 additions:

- **Structured logging:** middleware logs one JSON line per request with
  `event`, `method`, `path`, `status_code`, and `duration_ms`.
- **Health check:** `GET /health` runs a `SELECT 1` against SQLite (or reports
  memory storage healthy) and includes current search cache size.
- **CI:** GitHub Actions installs pinned dependencies and runs the full suite
  on every push and pull request.
- **Deployment:** see [DEPLOY.md](DEPLOY.md) for env vars, schema setup,
  production start, and fresh-clone test steps.

Example requests:

```bash
curl "http://127.0.0.1:8000/books?page=1&page_size=10"
curl "http://127.0.0.1:8000/books/search?q=python"

curl -X POST "http://127.0.0.1:8000/checkout" \
  -H "Content-Type: application/json" \
  -d '{"isbn": "9780132350884", "borrower_name": "Darshan"}'

curl -X POST "http://127.0.0.1:8000/return/L-0001"
curl "http://127.0.0.1:8000/loans/L-0001"
curl "http://127.0.0.1:8000/stats"
```

Example `/stats` response:

```json
{
  "cache": {
    "hits": 1,
    "misses": 1,
    "evictions": 0,
    "invalidations": 0,
    "size": 1,
    "max_size": 128
  }
}
```

## Run the tests

```bash
pytest -v
```

If `pytest` points at a different Python interpreter than your project
environment, use `python3 -m pytest -v`.

Test totals:

- API tests: 14
- Cache tests: 3
- Week 1 domain tests: 10
- Search tests: 6
- SQLite integration, concurrency, and backend-switch tests: 7
- Week 4 import, health, and logging tests: 6

Total: **46 tests**, all passing with no warnings.

## Run the demos

```bash
python3 demo.py
python3 api_demo.py
python3 sqlite_demo.py
python3 week4_demo.py
```
