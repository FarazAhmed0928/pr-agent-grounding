from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional


# --- Exceptions ---

class AuthError(Exception):
    """Base exception for authentication errors."""


class UserAlreadyExistsError(AuthError):
    """Raised when registering an email/username that already exists."""


class InvalidCredentialsError(AuthError):
    """Raised when username or password is incorrect."""


class AccountLockedError(AuthError):
    """Raised when an account is temporarily locked due to failed attempts."""

    def __init__(self, locked_until: datetime) -> None:
        self.locked_until = locked_until
        super().__init__(f"Account is locked until {locked_until.isoformat()}")


class InvalidResetTokenError(AuthError):
    """Raised when a password reset token is missing, invalid, or expired."""


class WeakPasswordError(AuthError):
    """Raised when a password does not meet minimum policy requirements."""


# --- Models ---

@dataclass
class User:
    username: str
    password_hash: str
    failed_attempts: int = 0
    locked_until: Optional[datetime] = None


@dataclass
class ResetTokenRecord:
    username: str
    token_hash: str
    expires_at: datetime
    used: bool = False


# --- Password Hashing Helpers ---

_PBKDF2_ITERATIONS = 310_000
_PBKDF2_ALGORITHM = "sha256"
_SALT_BYTES = 16


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt = secrets.token_bytes(_SALT_BYTES)
    dk = hashlib.pbkdf2_hmac(
        _PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_{_PBKDF2_ALGORITHM}${_PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    try:
        scheme, iter_str, salt_hex, hash_hex = stored_hash.split("$")
        if scheme != f"pbkdf2_{_PBKDF2_ALGORITHM}":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected_dk = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False

    actual_dk = hashlib.pbkdf2_hmac(
        _PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(actual_dk, expected_dk)


def _hash_token(token: str) -> str:
    """Hash a reset token with SHA-256 before storing it."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# --- Auth Service ---

class AuthService:
    """Manages user registration, login with lockout, and expiring password resets."""

    def __init__(
        self,
        max_failed_attempts: int = 5,
        lockout_duration: timedelta = timedelta(minutes=15),
        reset_token_ttl: timedelta = timedelta(minutes=30),
        min_password_length: int = 8,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.max_failed_attempts = max_failed_attempts
        self.lockout_duration = lockout_duration
        self.reset_token_ttl = reset_token_ttl
        self.min_password_length = min_password_length
        self._clock = clock

        # In-memory stores (replace with database/Redis queries in production)
        self._users: Dict[str, User] = {}
        self._reset_tokens: Dict[str, ResetTokenRecord] = {}

        # Precompute dummy hash to equalize timing when a user is not found
        self._dummy_hash = hash_password("dummy-password-for-timing-mitigation")

    def _validate_password(self, password: str) -> None:
        if len(password) < self.min_password_length:
            raise WeakPasswordError(
                f"Password must be at least {self.min_password_length} characters long."
            )

    @staticmethod
    def _normalize_username(username: str) -> str:
        return username.strip().lower()

    def register(self, username: str, password: str) -> User:
        """Create a new user account."""
        norm_username = self._normalize_username(username)
        if not norm_username:
            raise ValueError("Username cannot be empty.")
        if norm_username in self._users:
            raise UserAlreadyExistsError(f"User '{norm_username}' already exists.")

        self._validate_password(password)
        user = User(
            username=norm_username,
            password_hash=hash_password(password),
        )
        self._users[norm_username] = user
        return user

    def login(self, username: str, password: str) -> User:
        """Authenticate a user, enforcing account lockout after repeated failures."""
        norm_username = self._normalize_username(username)
        now = self._clock()
        user = self._users.get(norm_username)

        if user is None:
            # Perform dummy hash check to prevent username enumeration via timing
            verify_password(password, self._dummy_hash)
            raise InvalidCredentialsError("Invalid username or password.")

        # Check active lockout
        if user.locked_until is not None:
            if now < user.locked_until:
                raise AccountLockedError(user.locked_until)
            # Lockout window expired; reset counter before evaluating this attempt
            user.locked_until = None
            user.failed_attempts = 0

        if not verify_password(password, user.password_hash):
            user.failed_attempts += 1
            if user.failed_attempts >= self.max_failed_attempts:
                user.locked_until = now + self.lockout_duration
                raise AccountLockedError(user.locked_until)
            raise InvalidCredentialsError("Invalid username or password.")

        # Successful login resets failure tracking
        user.failed_attempts = 0
        user.locked_until = None
        return user

    def create_password_reset_token(self, username: str) -> Optional[str]:
        """
        Generate an expiring, single-use password reset token for the user.

        Returns the plaintext token (to be sent via email/SMS), or None if the user
        does not exist (allowing callers to avoid leaking account existence).
        """
        norm_username = self._normalize_username(username)
        user = self._users.get(norm_username)
        if user is None:
            return None

        # Invalidate any previously issued active tokens for this user
        for record in self._reset_tokens.values():
            if record.username == norm_username and not record.used:
                record.used = True

        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_token(raw_token)
        expires_at = self._clock() + self.reset_token_ttl

        self._reset_tokens[token_hash] = ResetTokenRecord(
            username=norm_username,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        return raw_token

    def reset_password(self, token: str, new_password: str) -> None:
        """Validate an expiring reset token and update the user's password."""
        self._validate_password(new_password)

        now = self._clock()
        token_hash = _hash_token(token)
        record = self._reset_tokens.get(token_hash)

        if record is None or record.used or now >= record.expires_at:
            raise InvalidResetTokenError("Reset token is invalid or has expired.")

        user = self._users.get(record.username)
        if user is None:
            raise InvalidResetTokenError("Reset token is invalid or has expired.")

        # Consume token, update password, and clear any active lockout
        record.used = True
        user.password_hash = hash_password(new_password)
        user.failed_attempts = 0
        user.locked_until = None

    def purge_expired_tokens(self) -> int:
        """Remove expired or used reset tokens from memory. Returns count removed."""
        now = self._clock()
        to_delete = [
            key
            for key, rec in self._reset_tokens.items()
            if rec.used or now >= rec.expires_at
        ]
        for key in to_delete:
            del self._reset_tokens[key]
        return len(to_delete)
