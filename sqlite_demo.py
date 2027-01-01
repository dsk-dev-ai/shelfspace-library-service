from __future__ import annotations

import sqlite3
import threading
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from library_service import NoCopyAvailableError
from seed_data import build_library

CLEAN_CODE_ISBN = "9780132350884"
CLEAN_CODER_ISBN = "9780137081073"
TODAY = date(2026, 12, 28)


def main() -> None:
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "shelfspace.db")
        service = build_library(storage="sqlite", db_path=db_path)
        print("ShelfSpace - Week 3 SQLite + cache + concurrency demo\n")

        first = service.search_books("python")
        second = service.search_books("python")
        stats = service.cache_stats()
        print(
            f"CACHE     repeated search -> {len(first)} results, "
            f"same={first == second}, hits={stats['hits']}, "
            f"misses={stats['misses']}"
        )

        loan = service.checkout(CLEAN_CODE_ISBN, "Darshan", today=TODAY)
        invalidated = service.cache_stats()
        print(
            f"CHECKOUT  {loan.loan_id} persisted -> cache size="
            f"{invalidated['size']}, invalidations={invalidated['invalidations']}"
        )

        restarted = build_library(storage="sqlite", db_path=db_path)
        persisted = restarted.get_loan(loan.loan_id)
        print(
            f"RESTART   new service instance -> loan={persisted.loan_id}, "
            f"borrower={persisted.borrower_name}, returned={persisted.returned}"
        )

        barrier = threading.Barrier(2)
        successes = []
        failures = []

        def attempt(borrower_name: str) -> None:
            barrier.wait()
            try:
                successes.append(
                    restarted.checkout(CLEAN_CODER_ISBN, borrower_name, today=TODAY)
                )
            except NoCopyAvailableError as error:
                failures.append(str(error))

        threads = [
            threading.Thread(target=attempt, args=("Darshan",)),
            threading.Thread(target=attempt, args=("Asha",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        print(
            f"RACE      2 concurrent checkouts for last copy -> "
            f"successes={len(successes)}, failures={len(failures)}"
        )
        print(
            f"          winner={successes[0].borrower_name} "
            f"({successes[0].loan_id}), rejected={failures[0]}"
        )
        with sqlite3.connect(db_path) as connection:
            active_loans = connection.execute(
                "SELECT COUNT(*) FROM loans WHERE returned = 0"
            ).fetchone()[0]
            available_copies = connection.execute(
                "SELECT COUNT(*) FROM copies WHERE is_available = 1"
            ).fetchone()[0]
        print(
            f"DB        active loans={active_loans}, "
            f"available copies={available_copies}"
        )


if __name__ == "__main__":
    main()
