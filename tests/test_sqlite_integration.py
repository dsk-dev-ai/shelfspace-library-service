from __future__ import annotations

import sqlite3
import threading
import time
from datetime import date

import pytest

from library_service import NoCopyAvailableError
from seed_data import build_library, populate_library
from sqlite_store import (
    SqliteBookRepository,
    SqliteDatabase,
    SqliteLoanRepository,
)

CLEAN_CODE_ISBN = "9780132350884"
CLEAN_CODER_ISBN = "9780137081073"
ZERO_COPY_ISBN = "9780136681588"
TODAY = date(2026, 12, 28)


def test_sqlite_state_persists_across_service_instances(tmp_path) -> None:
    db_path = str(tmp_path / "library.db")
    service = build_library(storage="sqlite", db_path=db_path)

    returned = service.checkout(CLEAN_CODE_ISBN, "Darshan", today=TODAY)
    service.return_copy(returned.loan_id)
    active = service.checkout(CLEAN_CODE_ISBN, "Asha", today=TODAY)
    assert service.available_copy_count(CLEAN_CODE_ISBN) == 1

    restarted = build_library(storage="sqlite", db_path=db_path)
    persisted = restarted.get_loan(active.loan_id)

    assert persisted.borrower_name == "Asha"
    assert persisted.returned is False
    assert persisted.due_date == active.due_date
    assert restarted.get_loan(returned.loan_id).returned is True
    assert restarted.available_copy_count(CLEAN_CODE_ISBN) == 1


def test_sold_out_end_to_end_against_sqlite_file(tmp_path) -> None:
    db_path = str(tmp_path / "soldout.db")
    service = build_library(storage="sqlite", db_path=db_path)

    loan = service.checkout(CLEAN_CODER_ISBN, "Darshan", today=TODAY)
    with pytest.raises(NoCopyAvailableError, match="No available copy"):
        service.checkout(CLEAN_CODER_ISBN, "Asha", today=TODAY)

    restarted = build_library(storage="sqlite", db_path=db_path)
    assert restarted.available_copy_count(CLEAN_CODER_ISBN) == 0
    assert restarted.get_loan(loan.loan_id).returned is False
    with pytest.raises(NoCopyAvailableError):
        restarted.checkout(CLEAN_CODER_ISBN, "Asha", today=TODAY)

    with sqlite3.connect(db_path) as connection:
        active_loans = connection.execute(
            "SELECT COUNT(*) FROM loans WHERE returned = 0"
        ).fetchone()[0]
        available = connection.execute(
            "SELECT is_available FROM copies WHERE copy_id = ?",
            (loan.copy.copy_id,),
        ).fetchone()[0]
    assert active_loans == 1
    assert available == 0


class CountingBookRepository(SqliteBookRepository):
    def __init__(self, database: SqliteDatabase) -> None:
        super().__init__(database)
        self.list_calls = 0

    def list(self):
        self.list_calls += 1
        return super().list()


def test_search_cache_avoids_repeated_sqlite_queries(tmp_path) -> None:
    db = SqliteDatabase(str(tmp_path / "cache.db"))
    books = CountingBookRepository(db)
    service = populate_library(books, SqliteLoanRepository(db))
    books.list_calls = 0

    first = service.search_books("python")
    calls_after_first = books.list_calls
    second = service.search_books("python")

    assert calls_after_first == 1
    assert books.list_calls == calls_after_first
    assert [book.isbn for book in first] == [book.isbn for book in second]
    stats = service.cache_stats()
    assert stats["hits"] == 1
    assert stats["misses"] == 1

    loan = service.checkout(CLEAN_CODE_ISBN, "Darshan", today=TODAY)
    assert service.cache_stats()["size"] == 0
    service.search_books("python")
    assert books.list_calls == calls_after_first + 1
    service.search_books("python")
    assert books.list_calls == calls_after_first + 1

    service.return_copy(loan.loan_id)
    assert service.cache_stats()["size"] == 0
    service.search_books("python")
    assert books.list_calls == calls_after_first + 2


@pytest.mark.parametrize("storage", ["memory", "sqlite"])
def test_switching_storage_backend_needs_no_service_changes(tmp_path, storage) -> None:
    service = build_library(
        storage=storage,
        db_path=str(tmp_path / "switch.db"),
    )

    loan = service.checkout(CLEAN_CODE_ISBN, "Darshan", today=TODAY)
    assert service.available_copy_count(CLEAN_CODE_ISBN) == 1
    returned = service.return_copy(loan.loan_id)
    assert returned.returned is True
    assert service.available_copy_count(CLEAN_CODE_ISBN) == 2
    with pytest.raises(NoCopyAvailableError):
        service.checkout(ZERO_COPY_ISBN, "Darshan", today=TODAY)
    assert service.search_books("clean architecture")[0].title == "Clean Architecture"


class SlowBookRepository(SqliteBookRepository):
    def list_copies(self):
        copies = super().list_copies()
        time.sleep(0.05)
        return copies


def test_concurrent_checkout_for_last_copy_allows_exactly_one(tmp_path) -> None:
    db = SqliteDatabase(str(tmp_path / "race.db"))
    service = populate_library(
        SlowBookRepository(db),
        SqliteLoanRepository(db),
    )
    barrier = threading.Barrier(2)
    successes = []
    failures = []

    def attempt(borrower_name: str) -> None:
        barrier.wait()
        try:
            successes.append(
                service.checkout(CLEAN_CODER_ISBN, borrower_name, today=TODAY)
            )
        except Exception as error:
            failures.append(error)

    threads = [
        threading.Thread(target=attempt, args=("Darshan",)),
        threading.Thread(target=attempt, args=("Asha",)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(successes) == 1
    assert len(failures) == 1
    assert isinstance(failures[0], NoCopyAvailableError)
    assert service.available_copy_count(CLEAN_CODER_ISBN) == 0


def test_api_end_to_end_against_sqlite_file(tmp_path) -> None:
    from fastapi.testclient import TestClient

    from app import create_app

    service = build_library("sqlite", str(tmp_path / "api.db"))
    client = TestClient(create_app(service))

    assert len(client.get("/books").json()) == 25
    checkout = client.post(
        "/checkout",
        json={"isbn": CLEAN_CODE_ISBN, "borrower_name": "Darshan"},
    )
    assert checkout.status_code == 201
    loan_id = checkout.json()["loan_id"]
    assert client.get(f"/loans/{loan_id}").json()["borrower_name"] == "Darshan"

    client.get("/books/search", params={"q": "python"})
    client.get("/books/search", params={"q": "python"})
    stats = client.get("/stats").json()["cache"]
    assert stats["hits"] == 1
    assert stats["misses"] == 1
