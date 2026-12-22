"""PostgreSQL access layer. One function per query, each function opens
and releases its own pooled connection so failures are easy to trace.
"""

import os

import pycountry
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

DATABASE_URL = os.getenv("DATABASE_URL", "")

_connection_pool = pool.SimpleConnectionPool(1, 10, dsn=DATABASE_URL)


def get_connection():
    return _connection_pool.getconn()


def release_connection(connection) -> None:
    _connection_pool.putconn(connection)


# ---------- users ----------

def create_user(email: str, password_hash: str) -> int:
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id",
                (email, password_hash),
            )
            new_user_id = cursor.fetchone()[0]
            connection.commit()
            return new_user_id
    finally:
        release_connection(connection)


def get_user_by_email(email: str) -> dict | None:
    connection = get_connection()
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                "SELECT id, email, password_hash, role, created_at FROM users WHERE email = %s",
                (email,),
            )
            return cursor.fetchone()
    finally:
        release_connection(connection)


def get_user_by_id(user_id: int) -> dict | None:
    connection = get_connection()
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                "SELECT id, email, password_hash, role, created_at FROM users WHERE id = %s",
                (user_id,),
            )
            return cursor.fetchone()
    finally:
        release_connection(connection)


def update_user_password(user_id: int, new_password_hash: str) -> None:
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (new_password_hash, user_id),
            )
            connection.commit()
    finally:
        release_connection(connection)


# ---------- countries and cities (reference data, filled in as users favorite places) ----------

def get_or_create_country(country_name: str) -> int:
    try:
        country_name = pycountry.countries.lookup(country_name).name
    except LookupError:
        raise ValueError(f"{country_name!r} is not a recognized country name")

    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM countries WHERE name = %s", (country_name,))
            existing_row = cursor.fetchone()
            if existing_row is not None:
                return existing_row[0]

            cursor.execute(
                "INSERT INTO countries (name) VALUES (%s) RETURNING id",
                (country_name,),
            )
            new_country_id = cursor.fetchone()[0]
            connection.commit()
            return new_country_id
    finally:
        release_connection(connection)


def get_or_create_city(country_name: str, city_name: str) -> int:
    country_id = get_or_create_country(country_name)

    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM city WHERE country_id = %s AND name = %s",
                (country_id, city_name),
            )
            existing_row = cursor.fetchone()
            if existing_row is not None:
                return existing_row[0]

            cursor.execute(
                "INSERT INTO city (country_id, name) VALUES (%s, %s) RETURNING id",
                (country_id, city_name),
            )
            new_city_id = cursor.fetchone()[0]
            connection.commit()
            return new_city_id
    finally:
        release_connection(connection)


# ---------- favorites ----------

def add_favorite(user_id: int, city_id: int) -> int:
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO favorites (user_id, city_id) VALUES (%s, %s)
                ON CONFLICT (user_id, city_id) DO UPDATE SET user_id = EXCLUDED.user_id
                RETURNING id
                """,
                (user_id, city_id),
            )
            favorite_id = cursor.fetchone()[0]
            connection.commit()
            return favorite_id
    finally:
        release_connection(connection)


def list_favorites(user_id: int) -> list[dict]:
    connection = get_connection()
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                SELECT favorites.id, city.name AS city_name, countries.name AS country_name
                FROM favorites
                JOIN city ON city.id = favorites.city_id
                JOIN countries ON countries.id = city.country_id
                WHERE favorites.user_id = %s
                ORDER BY favorites.created_at DESC
                """,
                (user_id,),
            )
            return cursor.fetchall()
    finally:
        release_connection(connection)


# ---------- health check ----------

def check_database_connection() -> bool:
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() is not None
    finally:
        release_connection(connection)
