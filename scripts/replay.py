"""Check real frost risk from your own machine, with no AWS account.

python3 scripts/replay.py              tonight
python3 scripts/replay.py 2026-01-12   a past night
"""
import pathlib
import sys
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from pala import forecast, risk  # noqa: E402
from pala.villages import VILLAGES  # noqa: E402

night = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
for village in VILLAGES.values():
    r = risk.score(forecast.fetch_night(village["lat"], village["lon"], night, replay=night < date.today()))
    print(f"{night} {village['name']:<10} {r['level']:<6} air {r['min_air_c']}°C  ground {r['min_ground_c']}°C  "
          f"wind {r['avg_wind_kmh']} km/h  cloud {r['avg_cloud_pct']}%")
