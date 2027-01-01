from __future__ import annotations

import os

from library_service import LibraryService
from models import Book, Copy
from sqlite_store import (
    SqliteBookRepository,
    SqliteDatabase,
    SqliteLoanRepository,
)
from store import BookRepository, LoanRepository

SEED_BOOKS: list[tuple[Book, int]] = [
    (Book("Clean Code", "Robert C. Martin", "9780132350884"), 2),
    (Book("The Clean Coder", "Robert C. Martin", "9780137081073"), 1),
    (Book("Clean Architecture", "Robert C. Martin", "9780134494166"), 1),
    (Book("Code Complete", "Steve McConnell", "9780735619678"), 1),
    (Book("The Pragmatic Programmer", "Andrew Hunt and David Thomas", "9780135957059"), 2),
    (Book("Design Patterns", "Erich Gamma and Richard Helm", "9780201633610"), 1),
    (Book("Refactoring", "Martin Fowler", "9780134757599"), 1),
    (
        Book(
            "Patterns of Enterprise Application Architecture",
            "Martin Fowler",
            "9780321127426",
        ),
        1,
    ),
    (Book("Domain-Driven Design", "Eric Evans", "9780321125217"), 1),
    (Book("Implementing Domain-Driven Design", "Vaughn Vernon", "9780321834577"), 1),
    (Book("Test-Driven Development", "Kent Beck", "9780321146533"), 1),
    (Book("Python Testing with pytest", "Brian Okken", "9781680502404"), 1),
    (Book("Python Crash Course", "Eric Matthes", "9781593279288"), 2),
    (Book("Fluent Python", "Luciano Ramalho", "9781492056355"), 1),
    (Book("Effective Python", "Brett Slatkin", "9780134853987"), 1),
    (Book("Learning Python", "Mark Lutz", "9781449355739"), 1),
    (Book("Python", "Guido van Rossum", "9780000000001"), 1),
    (
        Book(
            "The Go Programming Language",
            "Alan Donovan and Brian Kernighan",
            "9780134190440",
        ),
        1,
    ),
    (Book("Programming Rust", "Jim Blandy and Jason Orendorff", "9781492052593"), 1),
    (Book("Rust in Action", "Tim McNamara", "9781617294556"), 1),
    (
        Book(
            "Structure and Interpretation of Computer Programs",
            "Harold Abelson and Gerald Jay Sussman",
            "9780262510875",
        ),
        1,
    ),
    (Book("Introduction to Algorithms", "Thomas H. Cormen", "9780262046305"), 1),
    (Book("Algorithms", "Robert Sedgewick and Kevin Wayne", "9780321573513"), 1),
    (Book("The Art of Computer Programming", "Donald Knuth", "9780201896831"), 2),
    (
        Book(
            "Computer Networking: A Top-Down Approach",
            "James Kurose and Keith Ross",
            "9780136681588",
        ),
        0,
    ),
]


def populate_library(books, loans) -> LibraryService:
    if not books.list():
        copy_number = 1
        for book, copy_count in SEED_BOOKS:
            books.add(book)
            for _ in range(copy_count):
                books.add_copy(Copy(copy_id=f"C-{copy_number:03d}", book=book))
                copy_number += 1
    return LibraryService(books, loans)


def seed_library() -> LibraryService:
    return populate_library(BookRepository(), LoanRepository())


def build_library(
    storage: str | None = None,
    db_path: str | None = None,
) -> LibraryService:
    backend = (storage or os.getenv("SHELFSPACE_STORAGE", "sqlite")).lower()
    if backend == "memory":
        return populate_library(BookRepository(), LoanRepository())
    if backend == "sqlite":
        path = db_path or os.getenv("SHELFSPACE_DB", "shelfspace.db")
        database = SqliteDatabase(path)
        return populate_library(
            SqliteBookRepository(database),
            SqliteLoanRepository(database),
        )
    raise ValueError(
        f"Unknown storage backend {backend!r}; use 'memory' or 'sqlite'"
    )
