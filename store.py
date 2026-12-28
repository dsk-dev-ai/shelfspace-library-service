from __future__ import annotations

from models import Book, Copy, Loan


class BookRepository:
    def __init__(self) -> None:
        self._books: dict[str, Book] = {}
        self._copies: dict[str, Copy] = {}

    def add(self, book: Book) -> Book:
        self._books[book.isbn] = book
        return book

    def get(self, isbn: str) -> Book | None:
        return self._books.get(isbn)

    def list(self) -> list[Book]:
        return list(self._books.values())

    def add_copy(self, copy: Copy) -> Copy:
        self._copies[copy.copy_id] = copy
        return copy

    def get_copy(self, copy_id: str) -> Copy | None:
        return self._copies.get(copy_id)

    def list_copies(self) -> list[Copy]:
        return list(self._copies.values())


class LoanRepository:
    def __init__(self) -> None:
        self._loans: dict[str, Loan] = {}

    def add(self, loan: Loan) -> Loan:
        self._loans[loan.loan_id] = loan
        return loan

    def get(self, loan_id: str) -> Loan | None:
        return self._loans.get(loan_id)

    def list(self) -> list[Loan]:
        return list(self._loans.values())
