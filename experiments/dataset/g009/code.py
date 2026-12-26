"""library.py - Library management module with borrowing limits, late fees, and JSON persistence."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any


# --- Exceptions ---

class LibraryError(Exception):
    """Base exception for library operations."""


class BookNotFoundError(LibraryError):
    """Raised when a requested book ID does not exist."""


class MemberNotFoundError(LibraryError):
    """Raised when a requested member ID does not exist."""


class LoanNotFoundError(LibraryError):
    """Raised when a loan ID does not exist or is already closed."""


class BookUnavailableError(LibraryError):
    """Raised when no copies of a book are available to borrow."""


class BorrowLimitExceededError(LibraryError):
    """Raised when a member reaches their maximum allowed active loans."""


class DuplicateEntryError(LibraryError):
    """Raised when adding a book or member with an ID that already exists."""


# --- Data Models ---

@dataclass
class Book:
    book_id: str
    title: str
    author: str
    total_copies: int = 1
    available_copies: int | None = None

    def __post_init__(self) -> None:
        if self.available_copies is None:
            self.available_copies = self.total_copies
        if self.total_copies < 0:
            raise ValueError("total_copies cannot be negative.")
        if not (0 <= self.available_copies <= self.total_copies):
            raise ValueError("available_copies must be between 0 and total_copies.")


@dataclass
class Member:
    member_id: str
    name: str
    max_books: int | None = None  # Uses Library.default_max_books when None

    def __post_init__(self) -> None:
        if self.max_books is not None and self.max_books < 0:
            raise ValueError("max_books cannot be negative.")


@dataclass
class Loan:
    loan_id: str
    book_id: str
    member_id: str
    borrowed_at: str  # ISO 8601 date (YYYY-MM-DD)
    due_date: str     # ISO 8601 date (YYYY-MM-DD)
    returned_at: str | None = None
    late_fee: float = 0.0

    @property
    def is_active(self) -> bool:
        return self.returned_at is None


# --- Library Manager ---

class Library:
    """Manages books, members, loans, late fees, and disk persistence."""

    def __init__(
        self,
        default_max_books: int = 5,
        loan_period_days: int = 14,
        daily_late_fee: float = 0.50,
        storage_path: str | Path | None = None,
        auto_save: bool = True,
    ) -> None:
        if default_max_books < 0:
            raise ValueError("default_max_books cannot be negative.")
        if loan_period_days <= 0:
            raise ValueError("loan_period_days must be positive.")
        if daily_late_fee < 0:
            raise ValueError("daily_late_fee cannot be negative.")

        self.default_max_books = default_max_books
        self.loan_period_days = loan_period_days
        self.daily_late_fee = daily_late_fee
        self.storage_path = Path(storage_path) if storage_path else None
        self.auto_save = auto_save

        self.books: dict[str, Book] = {}
        self.members: dict[str, Member] = {}
        self.loans: dict[str, Loan] = {}

    # --- Catalog & Member Management ---

    def add_book(
        self,
        book_id: str,
        title: str,
        author: str,
        copies: int = 1,
    ) -> Book:
        if book_id in self.books:
            raise DuplicateEntryError(f"Book '{book_id}' already exists.")
        book = Book(book_id=book_id, title=title, author=author, total_copies=copies)
        self.books[book_id] = book
        self._maybe_save()
        return book

    def register_member(
        self,
        member_id: str,
        name: str,
        max_books: int | None = None,
    ) -> Member:
        if member_id in self.members:
            raise DuplicateEntryError(f"Member '{member_id}' already exists.")
        member = Member(member_id=member_id, name=name, max_books=max_books)
        self.members[member_id] = member
        self._maybe_save()
        return member

    def get_member_limit(self, member_id: str) -> int:
        member = self._get_member(member_id)
        return self.default_max_books if member.max_books is None else member.max_books

    def active_loans_for_member(self, member_id: str) -> list[Loan]:
        self._get_member(member_id)
        return [
            loan
            for loan in self.loans.values()
            if loan.member_id == member_id and loan.is_active
        ]

    # --- Borrowing & Returning ---

    def borrow_book(
        self,
        member_id: str,
        book_id: str,
        borrow_date: date | None = None,
        loan_days: int | None = None,
    ) -> Loan:
        member = self._get_member(member_id)
        book = self._get_book(book_id)

        limit = self.default_max_books if member.max_books is None else member.max_books
        active_count = len(self.active_loans_for_member(member_id))
        if active_count >= limit:
            raise BorrowLimitExceededError(
                f"Member '{member_id}' has reached the borrow limit of {limit} book(s)."
            )

        if book.available_copies is None or book.available_copies <= 0:
            raise BookUnavailableError(f"Book '{book_id}' has no available copies.")

        start = borrow_date or date.today()
        duration = self.loan_period_days if loan_days is None else loan_days
        if duration <= 0:
            raise ValueError("loan_days must be positive.")

        loan = Loan(
            loan_id=uuid.uuid4().hex[:12],
            book_id=book_id,
            member_id=member_id,
            borrowed_at=start.isoformat(),
            due_date=(start + timedelta(days=duration)).isoformat(),
        )

        book.available_copies -= 1
        self.loans[loan.loan_id] = loan
        self._maybe_save()
        return loan

    def return_book(
        self,
        loan_id: str,
        return_date: date | None = None,
    ) -> Loan:
        loan = self.loans.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan '{loan_id}' not found.")
        if not loan.is_active:
            raise LoanNotFoundError(f"Loan '{loan_id}' was already returned on {loan.returned_at}.")

        actual_return = return_date or date.today()
        borrowed_date = date.fromisoformat(loan.borrowed_at)
        if actual_return < borrowed_date:
            raise ValueError("return_date cannot be earlier than borrowed_at.")

        due = date.fromisoformat(loan.due_date)
        loan.returned_at = actual_return.isoformat()
        loan.late_fee = self.calculate_late_fee(due, actual_return)

        book = self._get_book(loan.book_id)
        assert book.available_copies is not None
        if book.available_copies < book.total_copies:
            book.available_copies += 1

        self._maybe_save()
        return loan

    def return_member_book(
        self,
        member_id: str,
        book_id: str,
        return_date: date | None = None,
    ) -> Loan:
        """Convenience method to return the oldest active loan for a member and book."""
        matches = [
            loan
            for loan in self.active_loans_for_member(member_id)
            if loan.book_id == book_id
        ]
        if not matches:
            raise LoanNotFoundError(
                f"No active loan found for member '{member_id}' and book '{book_id}'."
            )
        matches.sort(key=lambda l: l.borrowed_at)
        return self.return_book(matches[0].loan_id, return_date=return_date)

    # --- Late Fees ---

    def calculate_late_fee(self, due_date: date, return_date: date) -> float:
        overdue_days = max(0, (return_date - due_date).days)
        return round(overdue_days * self.daily_late_fee, 2)

    def get_current_late_fee(
        self,
        loan_id: str,
        as_of: date | None = None,
    ) -> float:
        loan = self.loans.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan '{loan_id}' not found.")
        if not loan.is_active:
            return loan.late_fee
        check_date = as_of or date.today()
        return self.calculate_late_fee(date.fromisoformat(loan.due_date), check_date)

    # --- Persistence ---

    def save(self, path: str | Path | None = None) -> Path:
        target = Path(path) if path else self.storage_path
        if target is None:
            raise ValueError("No storage path specified.")

        target.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {
            "config": {
                "default_max_books": self.default_max_books,
                "loan_period_days": self.loan_period_days,
                "daily_late_fee": self.daily_late_fee,
            },
            "books": [asdict(book) for book in self.books.values()],
            "members": [asdict(member) for member in self.members.values()],
            "loans": [asdict(loan) for loan in self.loans.values()],
        }

        # Atomic write to avoid corrupting existing data on failure
        fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".lib_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            os.replace(tmp_name, target)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

        self.storage_path = target
        return target

    @classmethod
    def load(cls, path: str | Path, auto_save: bool = True) -> Library:
        source = Path(path)
        with source.open("r", encoding="utf-8") as f:
            data = json.load(f)

        config = data.get("config", {})
        library = cls(
            default_max_books=config.get("default_max_books", 5),
            loan_period_days=config.get("loan_period_days", 14),
            daily_late_fee=config.get("daily_late_fee", 0.50),
            storage_path=source,
            auto_save=auto_save,
        )

        for b in data.get("books", []):
            book = Book(**b)
            library.books[book.book_id] = book

        for m in data.get("members", []):
            member = Member(**m)
            library.members[member.member_id] = member

        for l in data.get("loans", []):
            loan = Loan(**l)
            library.loans[loan.loan_id] = loan

        return library

    # --- Internal Helpers ---

    def _get_book(self, book_id: str) -> Book:
        book = self.books.get(book_id)
        if book is None:
            raise BookNotFoundError(f"Book '{book_id}' not found.")
        return book

    def _get_member(self, member_id: str) -> Member:
        member = self.members.get(member_id)
        if member is None:
            raise MemberNotFoundError(f"Member '{member_id}' not found.")
        return member

    def _maybe_save(self) -> None:
        if self.auto_save and self.storage_path is not None:
            self.save()
