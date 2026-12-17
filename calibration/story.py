"""Save the real night shown on the front page: Churu, 16 January 2023. Writes web/night.json."""
import json
import pathlib
import urllib.parse
from datetime import date, datetime, timedelta

from collect import STATIONS, get_json, station_minimums
from pala import forecast, risk

NIGHT, TOWN = date(2023, 1, 16), "Churu"

station_id, lat, lon = STATIONS[TOWN]
rows = forecast.fetch_night(lat, lon, NIGHT, replay=True, get_json=get_json)
night = risk.score(rows, TOWN)
query = urllib.parse.urlencode({"dataset": "global-hourly", "stations": station_id, "dataTypes": "TMP",
                                "startDate": NIGHT, "endDate": NIGHT + timedelta(days=1), "format": "json"})
readings = []
for row in get_json(f"https://www.ncei.noaa.gov/access/services/data/v1?{query}"):
    local = datetime.fromisoformat(row["DATE"]) + timedelta(hours=5, minutes=30)
    tenths, quality = row["TMP"].split(",")
    if f"{NIGHT}T18:00" <= local.isoformat() <= f"{NIGHT + timedelta(days=1)}T09:00" and tenths != "+9999":
        readings.append({"time": local.isoformat()[:16], "c": int(tenths) / 10})
story = {
    "town": TOWN, "night": str(NIGHT), "forecast_low_c": night["forecast_low_c"], "corrected_low_c": night["low_c"],
    "station_low_c": station_minimums(station_id, NIGHT, NIGHT + timedelta(days=1))[str(NIGHT + timedelta(days=1))],
    "hours": [{"time": row["time"], "forecast_c": row["temperature_2m"], "corrected_c": c}
              for row, c in zip(rows, night["hourly_c"])],
    "station": readings,
}
path = pathlib.Path(__file__).resolve().parent.parent / "web/night.json"
path.write_text(json.dumps(story, indent=1) + "\n")
print(path.read_text()[:300], story["station"], story["station_low_c"])
