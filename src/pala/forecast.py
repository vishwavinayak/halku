"""Hourly weather for one night (6 PM to 8 AM) from Open-Meteo. No API key needed."""
import json
import urllib.parse
import urllib.request
from datetime import date, timedelta

LIVE = "https://api.open-meteo.com/v1/forecast"
# Archived forecast-model output, with the same variables as the live API. Used by replay mode.
REPLAY = "https://historical-forecast-api.open-meteo.com/v1/forecast"
VARIABLES = ["temperature_2m", "soil_temperature_0cm", "wind_speed_10m", "cloud_cover", "dew_point_2m"]


class ForecastError(Exception):
    """The night could not be assessed. Callers must never treat this as 'no frost'."""


def _get_json(url):
    with urllib.request.urlopen(url, timeout=20) as response:
        return json.load(response)


def fetch_night(lat, lon, night, replay=False, get_json=_get_json):
    """Return the hourly rows for the night that starts on `night` (a date)."""
    query = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "hourly": ",".join(VARIABLES),
        "start_date": night.isoformat(), "end_date": (night + timedelta(days=1)).isoformat(),
        "timezone": "Asia/Kolkata", "wind_speed_unit": "kmh",
    })
    hourly = get_json(f"{REPLAY if replay else LIVE}?{query}").get("hourly")
    if not hourly:
        raise ForecastError("Forecast response had no hourly data")

    start, end = f"{night.isoformat()}T18:00", f"{(night + timedelta(days=1)).isoformat()}T08:00"
    rows = [
        {"time": t, **{name: hourly[name][i] for name in VARIABLES}}
        for i, t in enumerate(hourly["time"]) if start <= t <= end
    ]
    if len(rows) != 15 or any(row[name] is None for row in rows for name in VARIABLES):
        raise ForecastError(f"Incomplete forecast for the night of {night}")
    return rows


def parse_night(text):
    return date.fromisoformat(text)
