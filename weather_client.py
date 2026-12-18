"""Template client for an external weather provider.

This is a SAMPLE integration. Replace WEATHER_API_BASE_URL and the
response parsing below with the real provider you choose, and put the
real key only in your .env file (never commit it).
"""

import logging
import os

import requests

logger = logging.getLogger("weatherguy.weather_client")

WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "")
WEATHER_API_BASE_URL = os.getenv("WEATHER_API_BASE_URL", "https://api.example-weather.com/v1")
REQUEST_TIMEOUT_SECONDS = 5


def _request_weather(params: dict) -> dict | None:
    """Call the external weather API once, retry once on failure.

    Mirrors SYSTEM_DESIGN.md section 10: timeout after 5 seconds, retry once.
    """
    params = dict(params)
    params["apikey"] = WEATHER_API_KEY

    for attempt in range(2):
        try:
            response = requests.get(
                f"{WEATHER_API_BASE_URL}/current",
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as error:
            logger.warning("Weather API attempt %s failed: %s", attempt + 1, error)

    return None


def get_weather_by_city(city_name: str) -> dict | None:
    """Fetch current weather for a city name. Returns None if unavailable."""
    raw_data = _request_weather({"q": city_name})
    if raw_data is None:
        return None
    return _parse_weather_response(raw_data)


def get_weather_by_coordinates(latitude: float, longitude: float) -> dict | None:
    """Fetch current weather for a lat/lon pair. Returns None if unavailable."""
    raw_data = _request_weather({"lat": latitude, "lon": longitude})
    if raw_data is None:
        return None
    return _parse_weather_response(raw_data)


def _parse_weather_response(raw_data: dict) -> dict:
    """Normalize the provider's response into our own shape.

    TODO: adjust the field names below to match the real provider's
    response format once one is chosen.
    """
    return {
        "country": raw_data.get("country", "unknown"),
        "city": raw_data.get("city", "unknown"),
        "temperature_celsius": raw_data.get("temp_c"),
        "temperature_fahrenheit": raw_data.get("temp_f"),
        "description": raw_data.get("description", ""),
    }
