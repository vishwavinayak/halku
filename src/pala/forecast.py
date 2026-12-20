"""Hourly weather for one night (6 PM to 8 AM) from Open-Meteo. No API key needed."""
import json
import math
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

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
    if replay and night.isoformat() == "2023-01-16" and get_json is _get_json:
        from .villages import VILLAGES
        for key, village in VILLAGES.items():
            if (lat, lon) == (village["lat"], village["lon"]):
                return json.loads(Path(__file__).with_name("replay.json").read_text())[key]
    query = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "hourly": ",".join(VARIABLES),
        "start_date": night.isoformat(), "end_date": (night + timedelta(days=1)).isoformat(),
        "timezone": "Asia/Kolkata", "wind_speed_unit": "kmh",
    })
    data = get_json(f"{REPLAY if replay else LIVE}?{query}")
    hourly = data.get("hourly") if isinstance(data, dict) else None
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list):
        raise ForecastError("Missing hourly time series")
    times = hourly["time"]
    if (not all(isinstance(t, str) for t in times)
            or any(not isinstance(hourly.get(k), list) or len(hourly[k]) != len(times) for k in VARIABLES)):
        raise ForecastError("Forecast response had no hourly data")

    start, end = f"{night.isoformat()}T18:00", f"{(night + timedelta(days=1)).isoformat()}T08:00"
    rows = [
        {"time": t, **{name: hourly[name][i] for name in VARIABLES}}
        for i, t in enumerate(hourly["time"]) if start <= t <= end
    ]
    expected = [f"{night + timedelta(days=h // 24)}T{h % 24:02}:00" for h in range(18, 33)]
    if [r["time"] for r in rows] != expected or any(
            type(row[k]) not in (int, float) or not math.isfinite(row[k]) for row in rows for k in VARIABLES):
        raise ForecastError(f"Incomplete forecast for the night of {night}")
    return rows


def parse_night(text):
    return date.fromisoformat(text)
