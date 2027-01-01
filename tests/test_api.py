from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import create_app
from seed_data import seed_library

CLEAN_CODE_ISBN = "9780132350884"
CLEAN_CODER_ISBN = "9780137081073"
ZERO_COPY_ISBN = "9780136681588"
SEED_BOOK_COUNT = 25


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(seed_library()))


def test_list_books_returns_seeded_catalogue(client: TestClient) -> None:
    response = client.get("/books")

    assert response.status_code == 200
    books = response.json()
    assert len(books) == SEED_BOOK_COUNT
    assert len(books) >= 20
    clean_code = next(book for book in books if book["isbn"] == CLEAN_CODE_ISBN)
    assert clean_code["title"] == "Clean Code"
    assert clean_code["author"] == "Robert C. Martin"
    assert clean_code["available_copies"] == 2


def test_list_books_pagination_boundaries(client: TestClient) -> None:
    first_page = client.get("/books", params={"page": 1, "page_size": 5})
    second_page = client.get("/books", params={"page": 2, "page_size": 5})
    last_page = client.get("/books", params={"page": 5, "page_size": 5})
    beyond_last = client.get("/books", params={"page": 6, "page_size": 5})

    assert first_page.status_code == 200
    assert len(first_page.json()) == 5
    assert len(second_page.json()) == 5
    assert first_page.json()[0]["isbn"] != second_page.json()[0]["isbn"]
    assert len(last_page.json()) == 5
    assert beyond_last.json() == []


def test_checkout_success_and_get_loan(client: TestClient) -> None:
    response = client.post(
        "/checkout",
        json={"isbn": CLEAN_CODE_ISBN, "borrower_name": "Darshan"},
    )

    assert response.status_code == 201
    loan = response.json()
    assert loan["loan_id"] == "L-0001"
    assert loan["borrower_name"] == "Darshan"
    assert loan["returned"] is False
    assert loan["copy"]["is_available"] is False
    assert loan["copy"]["book"]["isbn"] == CLEAN_CODE_ISBN

    lookup = client.get(f"/loans/{loan['loan_id']}")
    assert lookup.status_code == 200
    assert lookup.json() == loan


def test_checkout_no_copies_returns_409(client: TestClient) -> None:
    response = client.post(
        "/checkout",
        json={"isbn": ZERO_COPY_ISBN, "borrower_name": "Darshan"},
    )

    assert response.status_code == 409
    assert "No available copy" in response.json()["detail"]


def test_checkout_after_last_copy_is_taken_returns_409(client: TestClient) -> None:
    first = client.post(
        "/checkout",
        json={"isbn": CLEAN_CODER_ISBN, "borrower_name": "Darshan"},
    )
    second = client.post(
        "/checkout",
        json={"isbn": CLEAN_CODER_ISBN, "borrower_name": "Asha"},
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_get_unknown_loan_returns_404(client: TestClient) -> None:
    response = client.get("/loans/L-9999")

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_return_loan_success_and_duplicate_return(client: TestClient) -> None:
    loan = client.post(
        "/checkout",
        json={"isbn": CLEAN_CODE_ISBN, "borrower_name": "Darshan"},
    ).json()

    returned = client.post(f"/return/{loan['loan_id']}")
    assert returned.status_code == 200
    assert returned.json()["returned"] is True
    assert returned.json()["copy"]["is_available"] is True

    lookup = client.get(f"/loans/{loan['loan_id']}")
    assert lookup.json()["returned"] is True

    duplicate = client.post(f"/return/{loan['loan_id']}")
    assert duplicate.status_code == 409


def test_return_unknown_loan_returns_404(client: TestClient) -> None:
    response = client.post("/return/L-9999")

    assert response.status_code == 404


def test_search_orders_exact_before_partial(client: TestClient) -> None:
    response = client.get("/books/search", params={"q": "python"})

    assert response.status_code == 200
    results = response.json()
    titles = [book["title"] for book in results]
    scores = [book["score"] for book in results]

    assert len(results) > 1
    assert titles[0] == "Python"
    assert scores[0] == 10
    assert scores == sorted(scores, reverse=True)
    assert all(score == 5 for score in scores[1:])


def test_search_common_word_returns_multiple_ranked_books(client: TestClient) -> None:
    response = client.get("/books/search", params={"q": "clean"})

    assert response.status_code == 200
    results = response.json()
    assert len(results) == 3
    assert all(result["score"] == 5 for result in results)
    assert {result["title"] for result in results} == {
        "Clean Code",
        "The Clean Coder",
        "Clean Architecture",
    }


def test_search_limited_to_top_ten(client: TestClient) -> None:
    response = client.get("/books/search", params={"q": "e"})

    assert response.status_code == 200
    results = response.json()
    assert len(results) == 10
    assert [book["score"] for book in results] == sorted(
        [book["score"] for book in results], reverse=True
    )


def test_search_requires_query(client: TestClient) -> None:
    assert client.get("/books/search").status_code == 422
    assert client.get("/books/search", params={"q": ""}).status_code == 422


def test_stats_reports_cache_hits_and_misses(client: TestClient) -> None:
    client.get("/books/search", params={"q": "python"})
    client.get("/books/search", params={"q": "python"})

    stats = client.get("/stats").json()["cache"]
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["size"] == 1


def test_stats_cache_invalidated_by_checkout(client: TestClient) -> None:
    client.get("/books/search", params={"q": "python"})
    client.post(
        "/checkout",
        json={"isbn": CLEAN_CODE_ISBN, "borrower_name": "Darshan"},
    )
    stats = client.get("/stats").json()["cache"]
    assert stats["invalidations"] == 1
    assert stats["size"] == 0
