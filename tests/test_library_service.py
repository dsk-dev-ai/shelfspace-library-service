from __future__ import annotations

from datetime import date, timedelta

import pytest

from library_service import (
    LibraryService,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    NoCopyAvailableError,
)
from models import Book, Copy
from store import BookRepository, LoanRepository

TODAY = date(2026, 12, 28)


@pytest.fixture
def book() -> Book:
    return Book(title="Clean Code", author="Robert C. Martin", isbn="9780132350884")


@pytest.fixture
def books(book: Book) -> BookRepository:
    repository = BookRepository()
    repository.add(book)
    repository.add_copy(Copy(copy_id="C-1", book=book))
    repository.add_copy(Copy(copy_id="C-2", book=book))
    return repository


@pytest.fixture
def loans() -> LoanRepository:
    return LoanRepository()


@pytest.fixture
def service(books: BookRepository, loans: LoanRepository) -> LibraryService:
    return LibraryService(books, loans)


def test_successful_checkout(service: LibraryService, books: BookRepository) -> None:
    loan = service.checkout("9780132350884", "Darshan", today=TODAY)

    assert loan.borrower_name == "Darshan"
    assert loan.returned is False
    assert loan.due_date == TODAY + timedelta(days=14)
    assert loan.copy.copy_id == "C-1"
    assert loan.copy.is_available is False


def test_checkout_uses_next_available_copy(service: LibraryService) -> None:
    first = service.checkout("9780132350884", "Darshan", today=TODAY)
    second = service.checkout("9780132350884", "Asha", today=TODAY)

    assert first.copy.copy_id == "C-1"
    assert second.copy.copy_id == "C-2"
    assert first.loan_id != second.loan_id


def test_checkout_with_no_copies_available(
    service: LibraryService, books: BookRepository
) -> None:
    books.get_copy("C-2").is_available = False
    books.get_copy("C-1").is_available = False

    with pytest.raises(NoCopyAvailableError, match="9780132350884"):
        service.checkout("9780132350884", "Darshan", today=TODAY)


def test_checkout_last_available_copy_then_next_attempt_fails(
    service: LibraryService, book: Book
) -> None:
    single = BookRepository()
    single.add(book)
    single.add_copy(Copy(copy_id="C-1", book=book))
    loan_repo = LoanRepository()
    svc = LibraryService(single, loan_repo)

    loan = svc.checkout(book.isbn, "Darshan", today=TODAY)

    with pytest.raises(NoCopyAvailableError):
        svc.checkout(book.isbn, "Asha", today=TODAY)
    assert loan.copy.is_available is False
    assert len(loan_repo.list()) == 1


def test_checkout_unknown_isbn_raises(service: LibraryService) -> None:
    with pytest.raises(NoCopyAvailableError):
        service.checkout("0000000000000", "Darshan", today=TODAY)


def test_successful_return(
    service: LibraryService, loans: LoanRepository
) -> None:
    loan = service.checkout("9780132350884", "Darshan", today=TODAY)

    returned = service.return_copy(loan.loan_id)

    assert returned.returned is True
    assert returned.copy.is_available is True
    assert loans.get(loan.loan_id) is returned


def test_returned_copy_can_be_checked_out_again(service: LibraryService) -> None:
    first = service.checkout("9780132350884", "Darshan", today=TODAY)
    service.return_copy(first.loan_id)

    second = service.checkout("9780132350884", "Asha", today=TODAY)

    assert second.copy.copy_id == first.copy.copy_id


def test_return_unknown_loan_raises(service: LibraryService) -> None:
    with pytest.raises(LoanNotFoundError):
        service.return_copy("L-9999")


def test_returning_twice_raises_clear_error(service: LibraryService) -> None:
    loan = service.checkout("9780132350884", "Darshan", today=TODAY)
    service.return_copy(loan.loan_id)

    with pytest.raises(LoanAlreadyReturnedError):
        service.return_copy(loan.loan_id)


def test_list_overdue_returns_only_past_due_unreturned_loans(
    service: LibraryService,
) -> None:
    first = service.checkout("9780132350884", "Darshan", today=TODAY)
    second = service.checkout("9780132350884", "Asha", today=TODAY)
    service.return_copy(second.loan_id)

    assert service.list_overdue(TODAY + timedelta(days=14)) == []
    overdue = service.list_overdue(TODAY + timedelta(days=15))
    assert [loan.loan_id for loan in overdue] == [first.loan_id]
