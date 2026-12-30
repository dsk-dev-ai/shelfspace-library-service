from __future__ import annotations

from fastapi.testclient import TestClient

from app import create_app
from seed_data import seed_library

CLEAN_CODE_ISBN = "9780132350884"
ZERO_COPY_ISBN = "9780136681588"


def main() -> None:
    client = TestClient(create_app(seed_library()))
    print("ShelfSpace - Week 2 REST API demo\n")

    search = client.get("/books/search", params={"q": "python"})
    print(f"GET /books/search?q=python -> {search.status_code}")
    for rank, book in enumerate(search.json()[:6], start=1):
        print(
            f"  {rank}. {book['title']:<26} score={book['score']:>2}  "
            f"{book['author']}"
        )

    checkout = client.post(
        "/checkout",
        json={"isbn": CLEAN_CODE_ISBN, "borrower_name": "Darshan"},
    )
    loan = checkout.json()
    print(
        f"\nPOST /checkout -> {checkout.status_code}  "
        f"loan_id={loan['loan_id']}  due={loan['due_date']}"
    )

    returned = client.post(f"/return/{loan['loan_id']}")
    print(
        f"POST /return/{loan['loan_id']} -> {returned.status_code}  "
        f"returned={returned.json()['returned']}  "
        f"copy_available={returned.json()['copy']['is_available']}"
    )

    no_copy = client.post(
        "/checkout",
        json={"isbn": ZERO_COPY_ISBN, "borrower_name": "Darshan"},
    )
    print(
        f"POST /checkout (no copies) -> {no_copy.status_code}  "
        f"{no_copy.json()['detail']}"
    )

    missing = client.get("/loans/L-9999")
    print(
        f"GET /loans/L-9999 -> {missing.status_code}  "
        f"{missing.json()['detail']}"
    )


if __name__ == "__main__":
    main()
