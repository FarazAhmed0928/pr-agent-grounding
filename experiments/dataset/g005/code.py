import hashlib
import hmac
import json
import secrets
from pathlib import Path
from typing import Optional

USERS_FILE = Path("users.json")
ITERATIONS = 600_000  # OWASP recommended minimum for PBKDF2-HMAC-SHA256


def hash_password(
    password: str,
    salt: Optional[bytes] = None,
    iterations: int = ITERATIONS,
) -> tuple[str, str]:
    """Hash a password with a cryptographic salt using PBKDF2-HMAC-SHA256."""
    if salt is None:
        salt = secrets.token_bytes(16)
    pwd_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return salt.hex(), pwd_hash.hex()


def load_users(filepath: Path = USERS_FILE) -> dict:
    """Load user records from a JSON file."""
    if not filepath.exists():
        return {}
    content = filepath.read_text(encoding="utf-8").strip()
    return json.loads(content) if content else {}


def save_users(users: dict, filepath: Path = USERS_FILE) -> None:
    """Save user records to a JSON file."""
    filepath.write_text(json.dumps(users, indent=2), encoding="utf-8")


def register_user(username: str, password: str, filepath: Path = USERS_FILE) -> bool:
    """Register a new user. Returns False if the username already exists."""
    username = username.strip()
    if not username or not password:
        raise ValueError("Username and password must not be empty.")

    users = load_users(filepath)
    if username in users:
        return False

    salt_hex, hash_hex = hash_password(password)
    users[username] = {
        "salt": salt_hex,
        "hash": hash_hex,
        "iterations": ITERATIONS,
    }
    save_users(users, filepath)
    return True


def check_password(username: str, password: str, filepath: Path = USERS_FILE) -> bool:
    """Verify a user's password against the stored hash."""
    users = load_users(filepath)
    record = users.get(username.strip())
    if not record:
        return False

    salt = bytes.fromhex(record["salt"])
    expected_hash = bytes.fromhex(record["hash"])
    iterations = record.get("iterations", ITERATIONS)

    _, computed_hash_hex = hash_password(password, salt=salt, iterations=iterations)
    return hmac.compare_digest(bytes.fromhex(computed_hash_hex), expected_hash)


if __name__ == "__main__":
    # Example usage
    if register_user("alice", "s3cur3-p@ssword"):
        print("User 'alice' registered.")
    else:
        print("User 'alice' already exists.")

    print("Correct password:", check_password("alice", "s3cur3-p@ssword"))  # True
    print("Wrong password:  ", check_password("alice", "wrong-password"))   # False
    print("Unknown user:    ", check_password("bob", "s3cur3-p@ssword"))    # False
