"""Pair every winter night's forecast with what a real weather station recorded.

Stations: NOAA Integrated Surface Database. Indian stations report the lowest temperature of the past
24 hours at 03:00 UTC (8:30 AM in India), which is the low of the night that has just ended.
Forecast: Open-Meteo's archive of past forecasts, read through the same code the app uses.
Writes calibration/nights.csv.
"""
import csv
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from pala import forecast, risk  # noqa: E402

STATIONS = {  # id, latitude, longitude
    "Churu": ("42170099999", 28.25, 74.917), "Sikar": ("42249099999", 27.617, 75.133),
    "Pilani": ("42174099999", 28.367, 75.583), "Bikaner": ("42165099999", 28.0, 73.3),
    "Ganganagar": ("42123099999", 29.917, 73.917), "Jaipur": ("42348099999", 26.817, 75.8),
    "Alwar": ("42255099999", 27.5, 76.583), "Agra": ("42260099999", 27.158, 77.961),
    "Hisar": ("42131099999", 29.167, 75.733), "Rohtak": ("42176099999", 28.833, 76.583),
    "Karnal": ("42137099999", 29.7, 77.033), "Patiala": ("42101099999", 30.333, 76.467),
    "Ludhiana": ("42099099999", 30.867, 75.933), "Amritsar": ("42071099999", 31.71, 74.797),
}
WINTERS = [(date(y, 12, 1), date(y + 1, 2, 10)) for y in (2022, 2023, 2024)]


def get_json(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                return json.load(response)
        except OSError:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def station_minimums(station_id, start, end):
    """Official overnight low by morning date. Nights without one are left out, never estimated."""
    query = urllib.parse.urlencode({
        "dataset": "global-hourly", "stations": station_id, "dataTypes": "KA1,KA2",
        "startDate": start, "endDate": end + timedelta(days=1), "format": "json"})
    lows = {}
    for row in get_json(f"https://www.ncei.noaa.gov/access/services/data/v1?{query}"):
        if row["DATE"][11:16] != "03:00":
            continue
        for field in (row.get("KA1"), row.get("KA2")):
            # "240,N,-0025,1": 24-hour period, minimum, tenths of a degree, quality code.
            hours, kind, tenths, quality = (field or "0,,,").split(",")
            if hours == "240" and kind == "N" and tenths != "+9999" and quality in "01459":
                lows[row["DATE"][:10]] = int(tenths) / 10
    return lows


def pairs(job):
    name, (start, end) = job
    station_id, lat, lon = STATIONS[name]
    recorded = station_minimums(station_id, start, end)
    query = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "hourly": ",".join(forecast.VARIABLES), "start_date": start,
        "end_date": end, "timezone": "Asia/Kolkata", "wind_speed_unit": "kmh"})
    archive = get_json(f"{forecast.REPLAY}?{query}")
    rows, night = [], start
    while night < end:
        morning = str(night + timedelta(days=1))
        try:
            hours = forecast.fetch_night(lat, lon, night, replay=True, get_json=lambda _: archive)
        except forecast.ForecastError:
            hours = None
        if hours and morning in recorded:
            rows.append({"station": name, "night": str(night), "station_min_c": recorded[morning],
                         **risk.features(hours)})
        night += timedelta(days=1)
    print(f"{name} {start.year}: {len(rows)} nights", flush=True)
    return rows


if __name__ == "__main__":
    jobs = [(name, winter) for name in STATIONS for winter in WINTERS]
    with ThreadPoolExecutor(3) as pool:
        found = [row for rows in pool.map(pairs, jobs) for row in rows]
    with open(HERE / "nights.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=found[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(found)
    print(len(found), "nights saved")
