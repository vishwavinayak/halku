"""Explainable frost-risk heuristic. Frost forms on cold, clear, still nights.

These thresholds are a heuristic, not an official IMD product.
"""
HIGH, MEDIUM, LOW, UNKNOWN = "HIGH", "MEDIUM", "LOW", "UNKNOWN"

AIR_HIGH_C, GROUND_HIGH_C, AIR_MEDIUM_C = 2.0, 0.0, 4.0
CALM_WIND_KMH, CLEAR_CLOUD_PCT = 8.0, 30.0


def features(rows):
    """The few numbers about a night that matter for frost."""
    count = len(rows)
    return {
        "air_min": round(min(r["temperature_2m"] for r in rows), 1),
        "ground_min": round(min(r["soil_temperature_0cm"] for r in rows), 1),
        "wind_mean": round(sum(r["wind_speed_10m"] for r in rows) / count, 1),
        "cloud_mean": round(sum(r["cloud_cover"] for r in rows) / count),
    }


def score(rows):
    """Turn one night of hourly rows into a risk level plus the numbers behind it."""
    min_air = min(r["temperature_2m"] for r in rows)
    min_ground = min(r["soil_temperature_0cm"] for r in rows)
    wind = sum(r["wind_speed_10m"] for r in rows) / len(rows)
    cloud = sum(r["cloud_cover"] for r in rows) / len(rows)
    clear_and_calm = wind < CALM_WIND_KMH and cloud < CLEAR_CLOUD_PCT

    if clear_and_calm and (min_air <= AIR_HIGH_C or min_ground <= GROUND_HIGH_C):
        level = HIGH
    elif min_air <= AIR_HIGH_C or min_ground <= GROUND_HIGH_C or (clear_and_calm and min_air <= AIR_MEDIUM_C):
        # Very cold but windy or cloudy is still worth showing, so it never drops to LOW.
        level = MEDIUM
    else:
        level = LOW
    return {"level": level, "min_air_c": round(min_air, 1), "min_ground_c": round(min_ground, 1),
            # What the farmer hears: frost can form on the ground while the air is still well above zero.
            "field_low_c": round(min(min_air, min_ground), 1),
            "avg_wind_kmh": round(wind, 1), "avg_cloud_pct": round(cloud),
            "coldest_at": min(rows, key=lambda r: r["soil_temperature_0cm"])["time"],
            "hourly_ground_c": [round(r["soil_temperature_0cm"], 1) for r in rows]}
