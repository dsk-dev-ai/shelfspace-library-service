from __future__ import annotations

import json
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from app import create_app
from seed_data import build_library

CLEAN_CODE_ISBN = "9780132350884"


def main() -> None:
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "shelfspace.db")
        service = build_library("sqlite", db_path)
        client = TestClient(create_app(service))
        print("ShelfSpace - Week 4 CI, bulk import & deploy readiness demo\n")

        health = client.get("/health")
        print(f"HEALTH    {health.status_code} -> {json.dumps(health.json())}")

        client.get("/books/search", params={"q": "python"})
        client.get("/books/search", params={"q": "python"})
        cache = client.get("/stats").json()["cache"]
        print(
            f"SEARCH    ranked 'python' x2 -> hits={cache['hits']} "
            f"misses={cache['misses']}"
        )

        before_import = client.get(
            "/books/search", params={"q": "Bulk Book 499"}
        ).json()

        unique_books = [
            {
                "title": f"Bulk Book {index}",
                "author": f"Author {index % 25}",
                "isbn": f"999{index:010d}",
            }
            for index in range(500)
        ]
        duplicate_existing = {
            "title": "Existing Clean Code",
            "author": "Duplicate",
            "isbn": CLEAN_CODE_ISBN,
        }
        payload = (
            unique_books
            + unique_books[:10]
            + [duplicate_existing, duplicate_existing]
        )

        started = time.perf_counter()
        imported = client.post("/books/import", json=payload)
        elapsed_ms = (time.perf_counter() - started) * 1000
        summary = imported.json()
        print(
            f"IMPORT    {summary['total']} rows -> added={summary['added']} "
            f"skipped={summary['skipped']} in {elapsed_ms:.1f} ms"
        )

        after_import = client.get(
            "/books/search", params={"q": "Bulk Book 499"}
        ).json()
        print(
            f"SEARCH    cache invalidated -> before={len(before_import)}, "
            f"after={len(after_import)}, top={after_import[0]['title']!r} "
            f"score={after_import[0]['score']}"
        )

        health_after = client.get("/health")
        print(
            f"HEALTH    {health_after.status_code} -> "
            f"{json.dumps(health_after.json())}"
        )

        checkout = client.post(
            "/checkout",
            json={"isbn": CLEAN_CODE_ISBN, "borrower_name": "Darshan"},
        )
        loan = checkout.json()
        print(
            f"CHECKOUT  {checkout.status_code} -> loan={loan['loan_id']} "
            f"due={loan['due_date']}"
        )
        print("CI        .github/workflows/ci.yml runs full pytest on every push")


if __name__ == "__main__":
    main()
