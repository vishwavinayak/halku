"""Decides whether to warn a town, from a forecast corrected with weather station records.

Forecast models often read too warm on the coldest nights. correction.json was learned from real station
lows (see calibration/) and tested on a winter it had never seen. It is not an official IMD product.
"""
import json
import pathlib

HIGH, LOW, UNKNOWN = "HIGH", "LOW", "UNKNOWN"
CORRECTION = json.loads((pathlib.Path(__file__).parent / "correction.json").read_text())


def features(rows):
    """The few numbers about a night that matter for frost."""
    count = len(rows)
    return {
        "air_min": round(min(r["temperature_2m"] for r in rows), 1),
        "ground_min": round(min(r["soil_temperature_0cm"] for r in rows), 1),
        "wind_mean": round(sum(r["wind_speed_10m"] for r in rows) / count, 1),
        "cloud_mean": round(sum(r["cloud_cover"] for r in rows) / count),
    }


def score(rows, station):
    """Turn one night of hourly rows into a risk level plus the numbers behind it."""
    night = features(rows)
    low = round(CORRECTION["base"] + CORRECTION["air"] * night["air_min"]
                + CORRECTION["ground"] * night["ground_min"] + CORRECTION["stations"][station], 1)
    shift = low - night["air_min"]
    return {"level": HIGH if low <= CORRECTION["alert_at_c"] else LOW,
            "low_c": low, "forecast_low_c": night["air_min"],
            "avg_wind_kmh": night["wind_mean"], "avg_cloud_pct": night["cloud_mean"],
            "coldest_at": min(rows, key=lambda r: r["temperature_2m"])["time"],
            "hourly_c": [round(r["temperature_2m"] + shift, 1) for r in rows]}
