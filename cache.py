"""Redis helpers: rate limiting, login lockout, OTP storage, sessions, and
the weather response cache.

TTL values here follow SYSTEM_DESIGN.md sections 7 and 8:
- OTP: 4 minutes
- Login session ("login timeout"): 6 minutes, refreshed on each use
- Account lockout after repeated failed logins: 10 minutes
- Weather response cache: 30 minutes (section 13 risk mitigation)
- Popular-city search counter: 3 days
"""

import json
import os

import redis

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))

OTP_TTL_SECONDS = 4 * 60
OTP_VERIFIED_TTL_SECONDS = 5 * 60
SESSION_TTL_SECONDS = 6 * 60
LOGIN_LOCKOUT_TTL_SECONDS = 10 * 60
MAX_FAILED_LOGIN_ATTEMPTS = 5
WEATHER_CACHE_TTL_SECONDS = 30 * 60
POPULAR_SEARCH_TTL_SECONDS = 3 * 24 * 60 * 60

redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    decode_responses=True,
)


# ---------- generic per-key rate limiting (fixed window) ----------

def check_rate_limit(key: str, max_requests: int, window_seconds: int) -> bool:
    """Return True if this call is allowed, False if the limit was exceeded."""
    current_count = redis_client.incr(key)
    if current_count == 1:
        redis_client.expire(key, window_seconds)
    return current_count <= max_requests


# ---------- OTP storage ----------

def store_otp(email: str, otp_code: str) -> None:
    redis_client.setex(f"otp:{email}", OTP_TTL_SECONDS, otp_code)


def get_otp(email: str) -> str | None:
    return redis_client.get(f"otp:{email}")


def delete_otp(email: str) -> None:
    redis_client.delete(f"otp:{email}")


def mark_otp_verified(email: str) -> None:
    redis_client.setex(f"otp_verified:{email}", OTP_VERIFIED_TTL_SECONDS, "1")


def is_otp_verified(email: str) -> bool:
    return redis_client.get(f"otp_verified:{email}") is not None


def clear_otp_verified(email: str) -> None:
    redis_client.delete(f"otp_verified:{email}")


# ---------- failed-login tracking and account lockout ----------

def record_failed_login(email: str) -> int:
    """Increment the failed-attempt counter and lock the account if it
    reaches MAX_FAILED_LOGIN_ATTEMPTS. Returns the new attempt count."""
    key = f"login_attempts:{email}"
    attempt_count = redis_client.incr(key)
    if attempt_count == 1:
        redis_client.expire(key, LOGIN_LOCKOUT_TTL_SECONDS)
    if attempt_count >= MAX_FAILED_LOGIN_ATTEMPTS:
        lock_account(email)
    return attempt_count


def reset_failed_login(email: str) -> None:
    redis_client.delete(f"login_attempts:{email}")


def lock_account(email: str) -> None:
    redis_client.setex(f"login_locked:{email}", LOGIN_LOCKOUT_TTL_SECONDS, "1")


def is_account_locked(email: str) -> bool:
    return redis_client.get(f"login_locked:{email}") is not None


# ---------- sessions (replaces a JWT: simpler for a junior dev to debug) ----------

def create_session(user_id: int, role: str) -> str:
    from security import generate_session_token

    session_id = generate_session_token()
    session_data = json.dumps({"user_id": user_id, "role": role})
    redis_client.setex(f"session:{session_id}", SESSION_TTL_SECONDS, session_data)
    return session_id


def get_session(session_id: str) -> dict | None:
    """Fetch the session and slide its expiry forward (login timeout
    resets on activity instead of always expiring 6 minutes after login)."""
    session_data = redis_client.get(f"session:{session_id}")
    if session_data is None:
        return None
    redis_client.expire(f"session:{session_id}", SESSION_TTL_SECONDS)
    return json.loads(session_data)


def delete_session(session_id: str) -> None:
    redis_client.delete(f"session:{session_id}")


# ---------- weather response cache + popular-city counter ----------

def cache_weather(city_key: str, weather_data: dict) -> None:
    redis_client.setex(f"weather:{city_key}", WEATHER_CACHE_TTL_SECONDS, json.dumps(weather_data))


def get_cached_weather(city_key: str) -> dict | None:
    cached_value = redis_client.get(f"weather:{city_key}")
    if cached_value is None:
        return None
    return json.loads(cached_value)


def track_city_search(city_key: str) -> None:
    key = f"search_count:{city_key}"
    new_count = redis_client.incr(key)
    if new_count == 1:
        redis_client.expire(key, POPULAR_SEARCH_TTL_SECONDS)
