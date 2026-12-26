"""Simple bank account module supporting deposit, withdraw, and transfer."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Union

Amount = Union[int, float, str, Decimal]


class BankAccountError(Exception):
    """Base exception for bank account operations."""


class InvalidAmountError(BankAccountError, ValueError):
    """Raised when a transaction amount is invalid or non-positive."""


class InsufficientFundsError(BankAccountError):
    """Raised when an account lacks sufficient balance for an operation."""


def _parse_amount(amount: Amount, *, allow_zero: bool = False) -> Decimal:
    """Validate and convert an input amount into a finite Decimal."""
    if isinstance(amount, bool):
        raise InvalidAmountError("Amount cannot be a boolean.")

    try:
        value = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    except (InvalidOperation, ValueError) as exc:
        raise InvalidAmountError(f"Invalid monetary amount: {amount!r}") from exc

    if not value.is_finite():
        raise InvalidAmountError("Amount must be a finite number.")

    if allow_zero:
        if value < Decimal("0"):
            raise InvalidAmountError("Amount cannot be negative.")
    elif value <= Decimal("0"):
        raise InvalidAmountError("Amount must be greater than zero.")

    return value


class BankAccount:
    """Represents a simple bank account with basic transaction operations."""

    def __init__(self, owner: str, initial_balance: Amount = "0.00") -> None:
        if not owner or not owner.strip():
            raise ValueError("Account owner name cannot be empty.")
        self._owner = owner.strip()
        self._balance = _parse_amount(initial_balance, allow_zero=True)

    @property
    def owner(self) -> str:
        """Return the account owner's name."""
        return self._owner

    @property
    def balance(self) -> Decimal:
        """Return the current account balance."""
        return self._balance

    def deposit(self, amount: Amount) -> Decimal:
        """Add funds to the account and return the updated balance."""
        value = _parse_amount(amount)
        self._balance += value
        return self._balance

    def withdraw(self, amount: Amount) -> Decimal:
        """Subtract funds from the account and return the updated balance."""
        value = _parse_amount(amount)
        if value > self._balance:
            raise InsufficientFundsError(
                f"Insufficient funds: attempted to withdraw {value}, "
                f"available balance is {self._balance}."
            )
        self._balance -= value
        return self._balance

    def transfer(self, target: BankAccount, amount: Amount) -> Decimal:
        """Transfer funds to another BankAccount and return this account's new balance."""
        if not isinstance(target, BankAccount):
            raise TypeError("Target must be a BankAccount instance.")
        if target is self:
            raise ValueError("Cannot transfer funds to the same account.")

        value = _parse_amount(amount)
        if value > self._balance:
            raise InsufficientFundsError(
                f"Insufficient funds: attempted to transfer {value}, "
                f"available balance is {self._balance}."
            )

        self._balance -= value
        target._balance += value
        return self._balance

    def __repr__(self) -> str:
        return f"BankAccount(owner={self._owner!r}, balance=Decimal({str(self._balance)!r}))"
