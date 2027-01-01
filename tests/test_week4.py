from __future__ import annotations

import json
import logging
import time

import pytest
from fastapi.testclient import TestClient

from app import create_app
from seed_data import build_library

CLEAN_CODE_ISBN = "9780132350884"


def test_import_500_plus_books_deduplicates_and_is_fast(tmp_path) -> None:
    service = build_library("sqlite", str(tmp_path / "import.db"))
    client = TestClient(create_app(service))

    before = client.get("/books/search", params={"q": "bulk"})
    assert before.status_code == 200
    assert before.json() == []

    unique_books = [
        {
            "title": f"Bulk Book {index}",
            "author": f"Author {index % 25}",
            "isbn": f"999{index:010d}",
        }
        for index in range(600)
    ]
    payload = unique_books + unique_books[:10] + [
        {
            "title": "Clean Code Duplicate",
            "author": "Duplicate Author",
            "isbn": CLEAN_CODE_ISBN,
        }
    ]

    started = time.perf_counter()
    response = client.post("/books/import", json=payload)
    elapsed = time.perf_counter() - started

    assert response.status_code == 200
    assert response.json() == {"added": 600, "skipped": 11, "total": 611}
    assert elapsed < 2.0
    assert len(service.list_books()) == 625

    after = client.get("/books/search", params={"q": "bulk"})
    assert after.status_code == 200
    assert len(after.json()) == 10
    assert all("Bulk Book" in book["title"] for book in after.json())


def test_import_accepts_wrapped_books_payload(tmp_path) -> None:
    service = build_library("memory")
    client = TestClient(create_app(service))

    response = client.post(
        "/books/import",
        json={
            "books": [
                {"title": "New Book", "author": "Author", "isbn": "new-1"},
                {"title": "Duplicate", "author": "Author", "isbn": "new-1"},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json() == {"added": 1, "skipped": 1, "total": 2}


@pytest.mark.parametrize("storage", ["memory", "sqlite"])
def test_health_reports_healthy_database_and_cache_size(tmp_path, storage) -> None:
    service = build_library(storage, str(tmp_path / "health.db"))
    client = TestClient(create_app(service))

    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "ok",
        "cache_size": 0,
    }

    client.get("/books/search", params={"q": "python"})
    assert client.get("/health").json()["cache_size"] == 1


def test_health_reports_unhealthy_database(monkeypatch) -> None:
    service = build_library("memory")
    monkeypatch.setattr(service, "storage_healthy", lambda: False)
    client = TestClient(create_app(service))

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "unhealthy"
    assert response.json()["database"] == "unreachable"


def test_request_logging_middleware_emits_structured_json(caplog) -> None:
    service = build_library("memory")
    client = TestClient(create_app(service))

    with caplog.at_level(logging.INFO, logger="shelfspace.api"):
        response = client.get("/health")

    assert response.status_code == 200
    entries = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "shelfspace.api" and record.getMessage().startswith("{")
    ]
    assert entries
    entry = entries[-1]
    assert entry["event"] == "http_request"
    assert entry["method"] == "GET"
    assert entry["path"] == "/health"
    assert entry["status_code"] == 200
    assert isinstance(entry["duration_ms"], (int, float))
    assert entry["duration_ms"] >= 0
