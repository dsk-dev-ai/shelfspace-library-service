from __future__ import annotations

import pytest

from library_service import SEARCH_RESULT_LIMIT, score_book
from models import Book
from seed_data import seed_library

PYTHON_EXACT = "Python"


@pytest.fixture
def service():
    return seed_library()


def test_score_book_scoring_rules() -> None:
    book = Book("Clean Code", "Robert C. Martin", "9780132350884")

    assert score_book(book, "clean code") == 10
    assert score_book(book, "CLEAN") == 5
    assert score_book(book, "martin") == 3
    assert score_book(book, "architecture") == 0


def test_search_books_exact_title_ranks_before_partial_matches(service) -> None:
    results = service.search_books("python")
    titles = [book.title for book in results]

    assert titles[0] == PYTHON_EXACT
    assert "Python Crash Course" in titles
    assert "Fluent Python" in titles
    assert all("python" in title.casefold() for title in titles)
    scores = [score_book(book, "python") for book in results]
    assert scores[0] == 10
    assert all(score == 5 for score in scores[1:])
    assert scores == sorted(scores, reverse=True)


def test_search_books_is_case_insensitive(service) -> None:
    lowercase = [book.isbn for book in service.search_books("python")]
    uppercase = [book.isbn for book in service.search_books("PYTHON")]

    assert lowercase == uppercase


def test_search_books_matches_author(service) -> None:
    results = service.search_books("martin")

    assert results
    assert all("martin" in book.author.casefold() for book in results)
    assert all(score_book(book, "martin") == 3 for book in results)


def test_search_books_limit_and_order(service) -> None:
    results = service.search_books("e")

    assert len(results) == SEARCH_RESULT_LIMIT
    scores = [score_book(book, "e") for book in results]
    assert scores == sorted(scores, reverse=True)


def test_search_books_empty_query_returns_nothing(service) -> None:
    assert service.search_books("   ") == []
