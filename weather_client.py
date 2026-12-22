"""Client for the OpenWeatherMap "current weather" API.

Put your real key in .env as WEATHER_API_KEY (never commit it).
Docs: https://openweathermap.org/current
"""

import logging
import os

import requests

logger = logging.getLogger("weatherguy.weather_client")

WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "")
WEATHER_API_BASE_URL = os.getenv("WEATHER_API_BASE_URL", "https://api.openweathermap.org/data/2.5")
REQUEST_TIMEOUT_SECONDS = 5


class CityNotFoundError(Exception):
    """Raised when OpenWeatherMap reports the city/location does not exist.

    This is a bad-input problem, not a service outage, so callers must
    not retry it and must not treat it the same as a 503.
    """


def _request_weather(params: dict) -> dict | None:
    """Call OpenWeatherMap once, retry once on a transient failure.

    Mirrors SYSTEM_DESIGN.md section 10: timeout after 5 seconds, retry once.
    A 404 (city not found) is raised immediately instead of retried, since
    retrying a nonexistent city wastes a call and will never succeed.
    """
    params = dict(params)
    params["appid"] = WEATHER_API_KEY
    params["units"] = "metric"

    for attempt in range(2):
        try:
            response = requests.get(
                f"{WEATHER_API_BASE_URL}/weather",
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            if response.status_code == 404:
                raise CityNotFoundError("City not found")
            response.raise_for_status()
            return response.json()
        except CityNotFoundError:
            raise
        except requests.RequestException as error:
            logger.warning("Weather API attempt %s failed: %s", attempt + 1, error)

    return None


def get_weather_by_city(city_name: str) -> dict | None:
    """Fetch current weather for a city name. Returns None on a transient
    failure. Raises CityNotFoundError if the city does not exist."""
    raw_data = _request_weather({"q": city_name})
    if raw_data is None:
        return None
    return _parse_weather_response(raw_data)


def get_weather_by_coordinates(latitude: float, longitude: float) -> dict | None:
    """Fetch current weather for a lat/lon pair. Returns None on a transient
    failure. Raises CityNotFoundError if the coordinates match nothing."""
    raw_data = _request_weather({"lat": latitude, "lon": longitude})
    if raw_data is None:
        return None
    return _parse_weather_response(raw_data)


def _parse_weather_response(raw_data: dict) -> dict:
    """Normalize OpenWeatherMap's response into our own shape.

    Note: OpenWeatherMap's "sys.country" is a 2-letter ISO code (e.g. "PH"),
    not a full country name. If a future requirement needs the full name
    here, that needs a separate code-to-name lookup.
    """
    temperature_celsius = raw_data["main"]["temp"]
    temperature_fahrenheit = (temperature_celsius * 9 / 5) + 32

    weather_conditions = raw_data.get("weather", [])
    description = weather_conditions[0]["description"] if weather_conditions else ""

    return {
        "country": raw_data.get("sys", {}).get("country", "unknown"),
        "city": raw_data.get("name", "unknown"),
        "temperature_celsius": round(temperature_celsius, 1),
        "temperature_fahrenheit": round(temperature_fahrenheit, 1),
        "description": description,
    }
