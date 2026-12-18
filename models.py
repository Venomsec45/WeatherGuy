"""Pydantic request/response schemas for the WeatherGuy API."""

import re

from pydantic import BaseModel, EmailStr, field_validator


PASSWORD_MIN_LENGTH = 8


def check_password_is_strong(password: str) -> str:
    """Raise ValueError if the password does not meet the strength rules."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters long")

    has_upper = re.search(r"[A-Z]", password) is not None
    has_lower = re.search(r"[a-z]", password) is not None
    has_digit = re.search(r"[0-9]", password) is not None
    has_special = re.search(r"[^A-Za-z0-9]", password) is not None

    if not has_upper:
        raise ValueError("Password must contain at least one uppercase letter")
    if not has_lower:
        raise ValueError("Password must contain at least one lowercase letter")
    if not has_digit:
        raise ValueError("Password must contain at least one digit")
    if not has_special:
        raise ValueError("Password must contain at least one special character")

    return password


class SignupRequest(BaseModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return check_password_is_strong(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class OTPVerifyRequest(BaseModel):
    email: EmailStr
    otp_code: str


class PasswordConfirmRequest(BaseModel):
    email: EmailStr
    new_password: str
    confirm_password: str

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return check_password_is_strong(value)

    @field_validator("confirm_password")
    @classmethod
    def validate_passwords_match(cls, value: str, info) -> str:
        new_password = info.data.get("new_password")
        if new_password is not None and value != new_password:
            raise ValueError("Passwords do not match")
        return value


class FavoriteCreateRequest(BaseModel):
    country_name: str
    city_name: str
