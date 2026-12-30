# ShelfSpace — Library Lending Service & REST API

A small library lending system built in layers: domain models, in-memory
repositories, business rules, and a FastAPI HTTP layer. Week 1 implemented the
domain model and service; Week 2 exposes it as a REST API with relevance-ranked
search.

## Module layout

| File | Responsibility |
| --- | --- |
| `models.py` | Dataclasses `Book`, `Copy`, and `Loan` |
| `store.py` | Dict-backed `BookRepository` and `LoanRepository` |
| `library_service.py` | `LibraryService` business rules, search scoring, and domain errors |
| `app.py` | FastAPI endpoints, request models, and exception-to-HTTP mapping |
| `seed_data.py` | 25-book catalogue used to seed the in-memory API store |
| `demo.py` | Runnable Week 1 walkthrough of checkout, return, and error paths |
| `api_demo.py` | Runnable Week 2 walkthrough of search ranking and HTTP status codes |
| `tests/test_library_service.py` | Week 1 unit tests for checkout and return logic |
| `tests/test_search.py` | Unit tests for search scoring, ordering, and limits |
| `tests/test_api.py` | API tests using FastAPI's `TestClient` |

Repositories only store and look up objects; all lending and search rules live
in `LibraryService`. The API layer only translates HTTP payloads to service
calls and maps domain exceptions to status codes.

## Domain rules

- `LibraryService.checkout(isbn, borrower_name)` finds an available copy for
  the ISBN, marks it unavailable, and creates a loan due 14 days later.
  Raises `NoCopyAvailableError` when no copy is free.
- `LibraryService.return_copy(loan_id)` marks the loan returned and frees the
  copy. Raises `LoanNotFoundError` for an unknown loan ID and
  `LoanAlreadyReturnedError` when a loan is returned twice.
- `LibraryService.search_books(query)` scores every book case-insensitively:
  `+10` exact title match, `+5` title contains query, `+3` author contains
  query. Results are sorted by score descending and capped at the top 10.
- `LibraryService.list_overdue(today)` returns unreturned loans whose due date
  is before `today`.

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

Example requests:

```bash
curl "http://127.0.0.1:8000/books?page=1&page_size=10"
curl "http://127.0.0.1:8000/books/search?q=python"

curl -X POST "http://127.0.0.1:8000/checkout" \
  -H "Content-Type: application/json" \
  -d '{"isbn": "9780132350884", "borrower_name": "Darshan"}'

curl -X POST "http://127.0.0.1:8000/return/L-0001"
curl "http://127.0.0.1:8000/loans/L-0001"
```

Example ranked search response (abridged):

```json
[
  {"isbn": "9780000000001", "title": "Python", "author": "Guido van Rossum", "score": 10, "available_copies": 1},
  {"isbn": "9781680502404", "title": "Python Testing with pytest", "author": "Brian Okken", "score": 5, "available_copies": 1}
]
```

The exact-title match outranks every partial title match.

## Run the tests

```bash
pytest -v
```

If `pytest` points at a different Python interpreter than your project
environment, use `python3 -m pytest -v`.

Week 1 unit tests: 10 · search unit tests: 6 · API tests: 12 · total 28.
All tests should pass with no warnings.

Run the Week 1 demo:

```bash
python3 demo.py
```

Run the Week 2 API demo:

```bash
python3 api_demo.py
```
