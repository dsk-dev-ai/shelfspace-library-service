from __future__ import annotations

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from library_service import (
    LibraryService,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    NoCopyAvailableError,
    score_book,
)
from models import Book, Loan
from seed_data import build_library


class CheckoutRequest(BaseModel):
    isbn: str
    borrower_name: str


def book_to_dict(book: Book) -> dict:
    return {
        "isbn": book.isbn,
        "title": book.title,
        "author": book.author,
    }


def loan_to_dict(loan: Loan) -> dict:
    return {
        "loan_id": loan.loan_id,
        "borrower_name": loan.borrower_name,
        "due_date": loan.due_date.isoformat(),
        "returned": loan.returned,
        "copy": {
            "copy_id": loan.copy.copy_id,
            "is_available": loan.copy.is_available,
            "book": book_to_dict(loan.copy.book),
        },
    }


def create_app(service: LibraryService | None = None) -> FastAPI:
    library = service if service is not None else build_library()
    app = FastAPI(title="ShelfSpace API", version="3.0.0")

    @app.exception_handler(NoCopyAvailableError)
    async def no_copy_handler(
        request: Request, exc: NoCopyAvailableError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(LoanNotFoundError)
    async def loan_not_found_handler(
        request: Request, exc: LoanNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(LoanAlreadyReturnedError)
    async def already_returned_handler(
        request: Request, exc: LoanAlreadyReturnedError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.get("/")
    def root() -> dict:
        return {
            "name": "ShelfSpace API",
            "docs": "/docs",
            "endpoints": [
                "GET /books",
                "GET /books/search?q=...",
                "POST /checkout",
                "POST /return/{loan_id}",
                "GET /loans/{loan_id}",
                "GET /stats",
            ],
        }

    @app.get("/stats")
    def stats() -> dict:
        return {"cache": library.cache_stats()}

    @app.get("/books")
    def list_books(
        page: int = Query(1, ge=1),
        page_size: int = Query(50, ge=1, le=100),
    ) -> list[dict]:
        books = library.list_books()
        start = (page - 1) * page_size
        page_items = books[start : start + page_size]
        return [
            {
                **book_to_dict(book),
                "available_copies": library.available_copy_count(book.isbn),
            }
            for book in page_items
        ]

    @app.get("/books/search")
    def search_books(q: str = Query(..., min_length=1)) -> list[dict]:
        books = library.search_books(q)
        return [
            {
                **book_to_dict(book),
                "score": score_book(book, q),
                "available_copies": library.available_copy_count(book.isbn),
            }
            for book in books
        ]

    @app.post("/checkout", status_code=201)
    def checkout(payload: CheckoutRequest) -> dict:
        loan = library.checkout(payload.isbn, payload.borrower_name)
        return loan_to_dict(loan)

    @app.post("/return/{loan_id}")
    def return_copy(loan_id: str) -> dict:
        loan = library.return_copy(loan_id)
        return loan_to_dict(loan)

    @app.get("/loans/{loan_id}")
    def get_loan(loan_id: str) -> dict:
        loan = library.get_loan(loan_id)
        return loan_to_dict(loan)

    return app


app = create_app()
