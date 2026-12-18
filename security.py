"""Password hashing and token/OTP generation helpers."""

import secrets

import bcrypt


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password with bcrypt (includes a random salt)."""
    password_bytes = plain_password.encode("utf-8")
    salt = bcrypt.gensalt()
    hashed_bytes = bcrypt.hashpw(password_bytes, salt)
    return hashed_bytes.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Check a plain-text password against its bcrypt hash."""
    password_bytes = plain_password.encode("utf-8")
    hash_bytes = password_hash.encode("utf-8")
    return bcrypt.checkpw(password_bytes, hash_bytes)


def generate_session_token() -> str:
    """Create a random, unguessable session id for the session cookie."""
    return secrets.token_urlsafe(32)


def generate_otp_code() -> str:
    """Create a random 6-digit OTP code, zero-padded."""
    otp_number = secrets.randbelow(1_000_000)
    return f"{otp_number:06d}"
