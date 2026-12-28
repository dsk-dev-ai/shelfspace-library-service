# ShelfSpace — Library Lending Service (Week 1)

A small library lending domain implemented as layered Python code with an
in-memory store. Domain models, storage, and business rules live in separate
modules so the storage layer can be swapped for a database later.

## Module layout

| File | Responsibility |
| --- | --- |
| `models.py` | Dataclasses `Book`, `Copy`, and `Loan` |
| `store.py` | Dict-backed `BookRepository` and `LoanRepository` |
| `library_service.py` | `LibraryService` business rules and domain errors |
| `demo.py` | Runnable walkthrough of checkout, return, and error paths |
| `tests/test_library_service.py` | Unit tests for checkout, return, and overdue logic |

## Domain rules

- `LibraryService.checkout(isbn, borrower_name)` finds an available copy for
  the ISBN, marks it unavailable, and creates a loan due 14 days later.
  Raises `NoCopyAvailableError` when no copy is free.
- `LibraryService.return_copy(loan_id)` marks the loan returned and frees the
  copy. Raises `LoanNotFoundError` for an unknown loan ID and
  `LoanAlreadyReturnedError` when a loan is returned twice.
- `LibraryService.list_overdue(today)` (stretch goal) returns unreturned loans
  whose due date is before `today`.

Repositories only store and look up objects; all lending rules live in
`LibraryService`.

## Run the tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -v
```

All 10 tests should pass with no warnings.

Run the demo:

```bash
python demo.py
```

## Quick usage

```python
from datetime import date

from library_service import LibraryService
from models import Book, Copy
from store import BookRepository, LoanRepository

books = BookRepository()
book = books.add(Book("Clean Code", "Robert C. Martin", "9780132350884"))
books.add_copy(Copy("C-1", book))

service = LibraryService(books, LoanRepository())
loan = service.checkout(book.isbn, "Darshan", today=date(2026, 12, 28))
service.return_copy(loan.loan_id)
```
