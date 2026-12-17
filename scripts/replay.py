"""Check real frost risk from your own machine, with no AWS account.

python3 scripts/replay.py              tonight
python3 scripts/replay.py 2023-01-16   a past night
"""
import pathlib
import sys
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from pala import forecast, risk  # noqa: E402
from pala.villages import VILLAGES  # noqa: E402

night = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
for village in VILLAGES.values():
    r = risk.score(forecast.fetch_night(village["lat"], village["lon"], night, replay=night < date.today()),
                   village["station"])
    print(f"{night} {village['name']:<15} {r['level']:<5} forecast {r['forecast_low_c']}°C  corrected {r['low_c']}°C  "
          f"wind {r['avg_wind_kmh']} km/h  cloud {r['avg_cloud_pct']}%")
