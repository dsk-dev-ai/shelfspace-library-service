from __future__ import annotations

from datetime import date

from library_service import (
    LibraryService,
    LoanAlreadyReturnedError,
    NoCopyAvailableError,
)
from models import Book, Copy
from store import BookRepository, LoanRepository


def main() -> None:
    today = date(2026, 12, 28)
    books = BookRepository()
    loans = LoanRepository()
    book = books.add(Book("Clean Code", "Robert C. Martin", "9780132350884"))
    books.add_copy(Copy("C-1", book))
    books.add_copy(Copy("C-2", book))
    service = LibraryService(books, loans)

    print("ShelfSpace - Library Lending Service (Week 1 demo)\n")

    first = service.checkout(book.isbn, "Darshan", today=today)
    print(
        f"CHECKOUT  {first.loan_id}: {book.title} ({first.copy.copy_id}) "
        f"-> {first.borrower_name}, due {first.due_date}"
    )

    second = service.checkout(book.isbn, "Asha", today=today)
    print(
        f"CHECKOUT  {second.loan_id}: {book.title} ({second.copy.copy_id}) "
        f"-> {second.borrower_name}, due {second.due_date}"
    )

    try:
        service.checkout(book.isbn, "Rahul", today=today)
    except NoCopyAvailableError as error:
        print(f"BLOCKED   third checkout -> {error}")

    returned = service.return_copy(first.loan_id)
    print(
        f"RETURN    {returned.loan_id}: copy {returned.copy.copy_id} "
        f"available again -> {returned.copy.is_available}"
    )

    try:
        service.return_copy(first.loan_id)
    except LoanAlreadyReturnedError as error:
        print(f"BLOCKED   duplicate return -> {error}")

    overdue = service.list_overdue(date(2027, 1, 12))
    print(f"OVERDUE   on 2027-01-12 -> {[loan.loan_id for loan in overdue]}")
    print("\nDemo complete: 2 checkouts, 1 return, 2 protected error paths.")


if __name__ == "__main__":
    main()
