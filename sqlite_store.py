from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Iterator

from models import Book, Copy, Loan

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    isbn TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS copies (
    copy_id TEXT PRIMARY KEY,
    isbn TEXT NOT NULL REFERENCES books(isbn) ON DELETE CASCADE,
    is_available INTEGER NOT NULL CHECK (is_available IN (0, 1))
);

CREATE TABLE IF NOT EXISTS loans (
    loan_id TEXT PRIMARY KEY,
    copy_id TEXT NOT NULL REFERENCES copies(copy_id),
    borrower_name TEXT NOT NULL,
    due_date TEXT NOT NULL,
    returned INTEGER NOT NULL DEFAULT 0 CHECK (returned IN (0, 1))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_loan_per_copy
    ON loans(copy_id) WHERE returned = 0;
"""


class SqliteDatabase:
    def __init__(self, path: str) -> None:
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._setup()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.path,
            timeout=5.0,
            isolation_level=None,
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        active = getattr(self._local, "connection", None)
        if active is not None:
            yield active
            return
        connection = self._connect()
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        active = getattr(self._local, "connection", None)
        if active is not None:
            yield active
            return

        connection = self._connect()
        self._local.connection = connection
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
            except BaseException:
                connection.execute("ROLLBACK")
                raise
            else:
                connection.execute("COMMIT")
        finally:
            self._local.connection = None
            connection.close()

    def _setup(self) -> None:
        with self.connection() as connection:
            connection.executescript(SCHEMA)


class SqliteBookRepository:
    def __init__(self, database: SqliteDatabase) -> None:
        self._db = database

    def add(self, book: Book) -> Book:
        with self._db.connection() as connection:
            connection.execute(
                """
                INSERT INTO books (isbn, title, author)
                VALUES (?, ?, ?)
                ON CONFLICT(isbn) DO UPDATE SET
                    title = excluded.title,
                    author = excluded.author
                """,
                (book.isbn, book.title, book.author),
            )
        return book

    def get(self, isbn: str) -> Book | None:
        with self._db.connection() as connection:
            row = connection.execute(
                "SELECT isbn, title, author FROM books WHERE isbn = ?",
                (isbn,),
            ).fetchone()
        if row is None:
            return None
        return Book(title=row["title"], author=row["author"], isbn=row["isbn"])

    def list(self) -> list[Book]:
        with self._db.connection() as connection:
            rows = connection.execute(
                "SELECT isbn, title, author FROM books ORDER BY rowid"
            ).fetchall()
        return [
            Book(title=row["title"], author=row["author"], isbn=row["isbn"])
            for row in rows
        ]

    def add_copy(self, copy: Copy) -> Copy:
        with self._db.connection() as connection:
            connection.execute(
                """
                INSERT INTO copies (copy_id, isbn, is_available)
                VALUES (?, ?, ?)
                ON CONFLICT(copy_id) DO UPDATE SET
                    isbn = excluded.isbn,
                    is_available = excluded.is_available
                """,
                (copy.copy_id, copy.book.isbn, int(copy.is_available)),
            )
        return copy

    def update_copy(self, copy: Copy) -> Copy:
        with self._db.connection() as connection:
            cursor = connection.execute(
                "UPDATE copies SET is_available = ? WHERE copy_id = ?",
                (int(copy.is_available), copy.copy_id),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Unknown copy {copy.copy_id}")
        return copy

    def get_copy(self, copy_id: str) -> Copy | None:
        with self._db.connection() as connection:
            row = connection.execute(
                """
                SELECT c.copy_id, c.is_available,
                       b.isbn AS book_isbn, b.title, b.author
                FROM copies c
                JOIN books b ON b.isbn = c.isbn
                WHERE c.copy_id = ?
                """,
                (copy_id,),
            ).fetchone()
        if row is None:
            return None
        return self._copy_from_row(row)

    def list_copies(self) -> list[Copy]:
        with self._db.connection() as connection:
            rows = connection.execute(
                """
                SELECT c.copy_id, c.is_available,
                       b.isbn AS book_isbn, b.title, b.author
                FROM copies c
                JOIN books b ON b.isbn = c.isbn
                ORDER BY c.rowid
                """
            ).fetchall()
        return [self._copy_from_row(row) for row in rows]

    def transaction(self):
        return self._db.transaction()

    def health_check(self) -> bool:
        try:
            with self._db.connection() as connection:
                connection.execute("SELECT 1").fetchone()
        except sqlite3.Error:
            return False
        return True

    @staticmethod
    def _copy_from_row(row: sqlite3.Row) -> Copy:
        book = Book(
            title=row["title"],
            author=row["author"],
            isbn=row["book_isbn"],
        )
        return Copy(
            copy_id=row["copy_id"],
            book=book,
            is_available=bool(row["is_available"]),
        )


class SqliteLoanRepository:
    def __init__(self, database: SqliteDatabase) -> None:
        self._db = database

    def add(self, loan: Loan) -> Loan:
        with self._db.connection() as connection:
            connection.execute(
                """
                INSERT INTO loans (loan_id, copy_id, borrower_name, due_date, returned)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    loan.loan_id,
                    loan.copy.copy_id,
                    loan.borrower_name,
                    loan.due_date.isoformat(),
                    int(loan.returned),
                ),
            )
        return loan

    def update_loan(self, loan: Loan) -> Loan:
        with self._db.connection() as connection:
            cursor = connection.execute(
                "UPDATE loans SET returned = ? WHERE loan_id = ?",
                (int(loan.returned), loan.loan_id),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Unknown loan {loan.loan_id}")
        return loan

    def get(self, loan_id: str) -> Loan | None:
        with self._db.connection() as connection:
            row = connection.execute(
                """
                SELECT l.loan_id, l.borrower_name, l.due_date, l.returned,
                       c.copy_id, c.is_available,
                       b.isbn AS book_isbn, b.title, b.author
                FROM loans l
                JOIN copies c ON c.copy_id = l.copy_id
                JOIN books b ON b.isbn = c.isbn
                WHERE l.loan_id = ?
                """,
                (loan_id,),
            ).fetchone()
        if row is None:
            return None
        return self._loan_from_row(row)

    def list(self) -> list[Loan]:
        with self._db.connection() as connection:
            rows = connection.execute(
                """
                SELECT l.loan_id, l.borrower_name, l.due_date, l.returned,
                       c.copy_id, c.is_available,
                       b.isbn AS book_isbn, b.title, b.author
                FROM loans l
                JOIN copies c ON c.copy_id = l.copy_id
                JOIN books b ON b.isbn = c.isbn
                ORDER BY l.rowid
                """
            ).fetchall()
        return [self._loan_from_row(row) for row in rows]

    def transaction(self):
        return self._db.transaction()

    def health_check(self) -> bool:
        try:
            with self._db.connection() as connection:
                connection.execute("SELECT 1").fetchone()
        except sqlite3.Error:
            return False
        return True

    @staticmethod
    def _loan_from_row(row: sqlite3.Row) -> Loan:
        book = Book(
            title=row["title"],
            author=row["author"],
            isbn=row["book_isbn"],
        )
        copy = Copy(
            copy_id=row["copy_id"],
            book=book,
            is_available=bool(row["is_available"]),
        )
        return Loan(
            loan_id=row["loan_id"],
            copy=copy,
            borrower_name=row["borrower_name"],
            due_date=date.fromisoformat(row["due_date"]),
            returned=bool(row["returned"]),
        )
