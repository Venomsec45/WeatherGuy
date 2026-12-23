"""WeatherGuy backend API.

Endpoints follow SYSTEM_DESIGN.md section 5. Business logic lives in the
sibling modules (database.py, cache.py, security.py, email_service.py,
weather_client.py); this file only wires HTTP requests to that logic.
"""

import logging
import os

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

import cache
import database
import email_service
import security
import weather_client
from models import (
    FavoriteCreateRequest,
    LoginRequest,
    OTPVerifyRequest,
    PasswordConfirmRequest,
    PasswordResetRequest,
    SignupRequest,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("weatherguy.main")

SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "session_id")
COOKIE_IS_SECURE = os.getenv("COOKIE_IS_SECURE", "true").lower() == "true"

GENERAL_RATE_LIMIT_MAX_REQUESTS = 20
GENERAL_RATE_LIMIT_WINDOW_SECONDS = 60

app = FastAPI(title="WeatherGuy API")


# ---------------------------------------------------------------------------
# shared dependencies
# ---------------------------------------------------------------------------

def get_client_ip(request: Request) -> str:
    if request.client is None:
        return "unknown"
    return request.client.host # Example: 201.1.34.56


def enforce_rate_limit(request: Request, route_name: str) -> None:
    client_ip = get_client_ip(request)
    rate_limit_key = f"rate_limit:{route_name}:{client_ip}" # Example: rate_limit:login:193.168.1.1
    is_allowed = cache.check_rate_limit(
        rate_limit_key,
        GENERAL_RATE_LIMIT_MAX_REQUESTS,
        GENERAL_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not is_allowed:
        raise HTTPException(status_code=429, detail="Too many requests, slow down")


def touch_session(session_id: str, response: Response) -> dict | None:
    """Slide the session's expiry forward (Redis + cookie) and return its
    data, or None if the session_id is missing/expired."""
    session_data = cache.get_session(session_id)
    if session_data is None:
        return None

    # Reissue the cookie with a fresh max_age so an active user's browser
    # does not drop it at the fixed 6-minute mark set at login time, even
    # though cache.get_session() already slid the Redis-side expiry forward.
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        secure=COOKIE_IS_SECURE,
        samesite="lax",
        max_age=cache.SESSION_TTL_SECONDS,
    )
    return session_data


def get_current_session(request: Request, response: Response) -> dict:
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id is None:
        raise HTTPException(status_code=401, detail="Not logged in")

    session_data = touch_session(session_id, response)
    if session_data is None:
        raise HTTPException(status_code=401, detail="Session expired, please log in again")

    return session_data


def keep_session_alive(request: Request, response: Response) -> None:
    """For routes that don't require login (e.g. public weather lookups):
    if the caller happens to have a session cookie, slide its expiry
    forward too, so a logged-in user actively using the app doesn't get
    logged out just because they haven't hit a login-required route."""
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id is not None:
        touch_session(session_id, response)


def require_admin_role(session: dict = Depends(get_current_session)) -> dict:
    # Re-check the role against Postgres instead of trusting the cached
    # session value, so a demotion takes effect immediately instead of
    # waiting up to SESSION_TTL_SECONDS for the Redis session to expire.
    current_user = database.get_user_by_id(session["user_id"])
    if current_user is None or current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return session


@app.get("/")
def root(request: Request) -> RedirectResponse:
    if request.cookies.get(SESSION_COOKIE_NAME) is None:
        return RedirectResponse(url="/v1/auth/login", status_code=302)
    return RedirectResponse(url="/v1/weather", status_code=302)


# ---------------------------------------------------------------------------
# auth: signup
# ---------------------------------------------------------------------------

@app.get("/v1/auth/signup")
def get_signup_info() -> dict:
    return {"message": "Submit email and password via POST to create an account"}


@app.post("/v1/auth/signup", status_code=201)
def create_account(payload: SignupRequest, request: Request) -> dict:
    enforce_rate_limit(request, "signup")

    existing_user = database.get_user_by_email(payload.email)
    if existing_user is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    password_hash = security.hash_password(payload.password)
    new_user_id = database.create_user(payload.email, password_hash)

    return {"id": new_user_id, "email": payload.email}


# ---------------------------------------------------------------------------
# auth: login / logout
# ---------------------------------------------------------------------------

@app.get("/v1/auth/login")
def get_login_info() -> dict:
    return {"message": "Submit email and password via POST to log in"}


@app.post("/v1/auth/login")
def log_in(payload: LoginRequest, request: Request, response: Response) -> dict:
    enforce_rate_limit(request, "login")

    if cache.is_account_locked(payload.email):
        raise HTTPException(
            status_code=401,
            detail="Account temporarily locked due to repeated failed logins, try again later",
        )

    user_row = database.get_user_by_email(payload.email)
    login_is_valid = user_row is not None and security.verify_password(
        payload.password, user_row["password_hash"]
    )

    if not login_is_valid:
        cache.record_failed_login(payload.email)
        raise HTTPException(status_code=401, detail="Invalid email or password")

    cache.reset_failed_login(payload.email)
    session_id = cache.create_session(user_row["id"], user_row["role"])

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        secure=COOKIE_IS_SECURE,
        samesite="lax",
        max_age=cache.SESSION_TTL_SECONDS,
    )

    return {"id": user_row["id"], "email": user_row["email"], "role": user_row["role"]}


@app.post("/v1/auth/logout")
def log_out(
    request: Request,
    response: Response,
    session: dict = Depends(get_current_session),
) -> dict:
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id is not None:
        cache.delete_session(session_id)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return {"message": "Logged out"}


# ---------------------------------------------------------------------------
# auth: password reset (request -> otp -> confirm)
# ---------------------------------------------------------------------------

@app.get("/v1/auth/password-reset")
def get_password_reset_info() -> dict:
    return {"message": "Submit your email via POST to receive a one-time code"}


@app.post("/v1/auth/password-reset")
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
) -> dict:
    enforce_rate_limit(request, "password-reset")

    user_row = database.get_user_by_email(payload.email)
    if user_row is not None:
        otp_code = security.generate_otp_code()
        cache.store_otp(payload.email, otp_code)
        background_tasks.add_task(email_service.send_otp_email, payload.email, otp_code)

    return {"message": "If this email exists, we sent a reset code"}


@app.get("/v1/auth/otp")
def get_otp_info() -> dict:
    return {"message": "Submit your email and the OTP code from your email via POST"}


@app.post("/v1/auth/otp")
def verify_otp(payload: OTPVerifyRequest, request: Request) -> dict:
    enforce_rate_limit(request, "otp")

    stored_otp_code = cache.get_otp(payload.email)
    if stored_otp_code is None or stored_otp_code != payload.otp_code:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP code")

    cache.delete_otp(payload.email)
    cache.mark_otp_verified(payload.email)

    return {"message": "OTP verified, you may now set a new password"}


@app.get("/v1/auth/password-confirm")
def get_password_confirm_info() -> dict:
    return {"message": "Submit email, new_password, and confirm_password via POST"}


@app.post("/v1/auth/password-confirm")
def confirm_new_password(payload: PasswordConfirmRequest, request: Request) -> dict:
    enforce_rate_limit(request, "password-confirm")

    if not cache.is_otp_verified(payload.email):
        raise HTTPException(status_code=400, detail="OTP verification is required first")

    user_row = database.get_user_by_email(payload.email)
    if user_row is None:
        raise HTTPException(status_code=400, detail="Account not found")

    new_password_hash = security.hash_password(payload.new_password)
    database.update_user_password(user_row["id"], new_password_hash)
    cache.clear_otp_verified(payload.email)

    return {"message": "Password updated successfully"}


# ---------------------------------------------------------------------------
# weather
# ---------------------------------------------------------------------------

def fetch_weather_with_cache(cache_key: str, fetch_function, *fetch_args) -> dict:
    """Check the Redis cache first, fall back to the external API on a miss."""
    cached_weather = cache.get_cached_weather(cache_key)
    if cached_weather is not None:
        return cached_weather

    try:
        fresh_weather = fetch_function(*fetch_args)
    except weather_client.CityNotFoundError:
        raise HTTPException(status_code=400, detail="Please enter a valid city name")

    if fresh_weather is None:
        raise HTTPException(status_code=503, detail="Weather service is temporarily unavailable")

    cache.cache_weather(cache_key, fresh_weather)
    return fresh_weather


@app.get("/v1/weather")
def get_weather(
    city: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    _: None = Depends(keep_session_alive),
) -> dict:
    if city is not None:
        cache_key = f"city:{city.lower()}"
        return fetch_weather_with_cache(cache_key, weather_client.get_weather_by_city, city)

    if lat is not None and lon is not None:
        cache_key = f"coords:{lat}:{lon}"
        return fetch_weather_with_cache(
            cache_key, weather_client.get_weather_by_coordinates, lat, lon
        )

    raise HTTPException(status_code=400, detail="Provide a city name, or both lat and lon")


@app.get("/v1/weather/search/{city}")
def search_weather_by_city(
    city: str, request: Request, _: None = Depends(keep_session_alive)
) -> dict:
    enforce_rate_limit(request, "weather-search")

    if not city.strip():
        raise HTTPException(status_code=400, detail="Please enter a valid city name")

    city_key = city.lower().strip()
    cache.track_city_search(city_key)
    return fetch_weather_with_cache(f"city:{city_key}", weather_client.get_weather_by_city, city)


# ---------------------------------------------------------------------------
# favorites
# ---------------------------------------------------------------------------

@app.get("/v1/weather/favorites")
def get_favorites(session: dict = Depends(get_current_session)) -> list[dict]:
    return database.list_favorites(session["user_id"])


@app.post("/v1/weather/favorites", status_code=201)
def add_favorite_city(
    payload: FavoriteCreateRequest,
    session: dict = Depends(get_current_session),
) -> dict:
    try:
        city_id = database.get_or_create_city(payload.country_name, payload.city_name)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    favorite_id = database.add_favorite(session["user_id"], city_id)
    return {"id": favorite_id, "country_name": payload.country_name, "city_name": payload.city_name}


# ---------------------------------------------------------------------------
# health (admin only)
# ---------------------------------------------------------------------------

@app.get("/v1/health")
def health_check(session: dict = Depends(require_admin_role)) -> JSONResponse:
    try:
        database_is_up = database.check_database_connection()
    except Exception as error:  # noqa: BLE001 - health check must not crash on a DB error
        logger.error("Health check database error: %s", error)
        database_is_up = False

    try:
        redis_is_up = cache.redis_client.ping()
    except Exception as error:  # noqa: BLE001 - health check must not crash on a Redis error
        logger.error("Health check redis error: %s", error)
        redis_is_up = False

    is_healthy = database_is_up and redis_is_up
    status_code = 200 if is_healthy else 503

    if not is_healthy:
        email_service.send_health_alert_email(
            "WeatherGuy health check failed",
            f"database_up={database_is_up}, redis_up={redis_is_up}",
        )

    return JSONResponse(
        status_code=status_code,
        content={"database": "up" if database_is_up else "down", "redis": "up" if redis_is_up else "down"},
    )
