from __future__ import annotations

from datetime import date, timedelta

from models import Copy, Loan
from store import BookRepository, LoanRepository

LOAN_PERIOD_DAYS = 14


class LibraryError(Exception):
    pass


class NoCopyAvailableError(LibraryError):
    pass


class LoanNotFoundError(LibraryError):
    pass


class LoanAlreadyReturnedError(LibraryError):
    pass


class LibraryService:
    def __init__(
        self,
        book_repository: BookRepository,
        loan_repository: LoanRepository,
    ) -> None:
        self._books = book_repository
        self._loans = loan_repository

    def checkout(
        self,
        isbn: str,
        borrower_name: str,
        today: date | None = None,
    ) -> Loan:
        copy = self._find_available_copy(isbn)
        if copy is None:
            raise NoCopyAvailableError(f"No available copy for ISBN {isbn}")

        copy.is_available = False
        loan = Loan(
            loan_id=self._next_loan_id(),
            copy=copy,
            borrower_name=borrower_name,
            due_date=(today or date.today()) + timedelta(days=LOAN_PERIOD_DAYS),
        )
        return self._loans.add(loan)

    def return_copy(self, loan_id: str) -> Loan:
        loan = self._loans.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan {loan_id} not found")
        if loan.returned:
            raise LoanAlreadyReturnedError(f"Loan {loan_id} was already returned")

        loan.returned = True
        loan.copy.is_available = True
        return loan

    def list_overdue(self, today: date) -> list[Loan]:
        return [
            loan
            for loan in self._loans.list()
            if not loan.returned and loan.due_date < today
        ]

    def _find_available_copy(self, isbn: str) -> Copy | None:
        for copy in self._books.list_copies():
            if copy.book.isbn == isbn and copy.is_available:
                return copy
        return None

    def _next_loan_id(self) -> str:
        sequence = len(self._loans.list()) + 1
        while self._loans.get(f"L-{sequence:04d}") is not None:
            sequence += 1
        return f"L-{sequence:04d}"
