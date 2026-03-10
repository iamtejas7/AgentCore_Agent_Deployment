"""
tools/external/weather_tool.py — Real weather via OpenWeatherMap API
Used to give shipping delay heads-up or delivery context to customers.
"""

import os
import json
import ssl
import logging
import urllib.request
import urllib.parse
from strands import tool

logger = logging.getLogger(__name__)


def _j(data) -> str:
    return json.dumps(data, indent=2)


def _get_api_key():
    """Get OpenWeatherMap API key from env var or bundled config file."""
    key = os.environ.get("OPENWEATHER_API_KEY", "")
    if key:
        logger.info("API key loaded from env var")
        return key
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "config.json")
    logger.info("Trying config file: %s (exists=%s)", config_path, os.path.exists(config_path))
    try:
        with open(config_path) as f:
            key = json.load(f).get("OPENWEATHER_API_KEY", "")
            logger.info("API key loaded from config.json: %s", "yes" if key else "empty")
            return key
    except Exception as e:
        logger.error("Failed to read config.json: %s", e)
        return ""


@tool
def get_weather_for_city(city: str) -> str:
    """
    Get current weather for a city. Useful for flagging potential shipping
    delays due to severe weather at a customer's delivery location.

    Args:
        city: City name (e.g. 'New York', 'London', 'Sydney')

    Returns:
        JSON with temperature, conditions, humidity, and wind speed
    """
    api_key = _get_api_key()
    if not api_key:
        return _j({"error": "OPENWEATHER_API_KEY not configured."})

    try:
        encoded_city = urllib.parse.quote(city)
        url = (
            f"https://api.openweathermap.org/data/2.5/weather"
            f"?q={encoded_city}&appid={api_key}&units=metric"
        )
        ssl_ctx = ssl.create_default_context()
        try:
            import certifi
            ssl_ctx.load_verify_locations(certifi.where())
        except ImportError:
            ssl_ctx.check_hostname = False
            ssl_ctx.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(url, timeout=8, context=ssl_ctx) as resp:
            data = json.loads(resp.read())

        return _j({
            "city":        data["name"],
            "country":     data["sys"]["country"],
            "temperature": f"{data['main']['temp']}°C",
            "feels_like":  f"{data['main']['feels_like']}°C",
            "conditions":  data["weather"][0]["description"].title(),
            "humidity":    f"{data['main']['humidity']}%",
            "wind_speed":  f"{data['wind']['speed']} m/s",
            "note":        "Severe weather may cause shipping delays of 1-2 days."
                           if data["weather"][0]["id"] < 700 else "Weather looks clear for delivery.",
        })
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return _j({"error": f"City '{city}' not found. Try a different spelling."})
        return _j({"error": f"Weather API error: HTTP {e.code}"})
    except Exception as exc:
        return _j({"error": f"Could not fetch weather: {str(exc)}"})