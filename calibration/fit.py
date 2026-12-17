"""Learn the station correction from two winters, then test it on the winter it has never seen.

Trains on 2023-24 and 2024-25. Tests on 2022-23, the winter of the January 2023 frost.
Writes src/pala/correction.json and calibration/results.json. Run collect.py first to refresh nights.csv.
"""
import csv
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
TEST_WINTER = 2022
FROST_AIR_C = 4.0    # Station air at or below this: frost can form on the ground and on leaves.
SEVERE_AIR_C = 2.0
SHRINK = 10          # Pulls a station with few nights towards the average of all stations.
CUTOFFS = (3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0)
CATCH_AT_LEAST = 0.6  # Pick the strictest cut-off that still catches this share of frost nights.


def load():
    with open(HERE / "nights.csv") as file:
        rows = [{k: v if k in ("station", "night") else float(v) for k, v in row.items()}
                for row in csv.DictReader(file)]
    for row in rows:
        year, month = int(row["night"][:4]), int(row["night"][5:7])
        row["winter"] = year if month == 12 else year - 1
    return rows


def solve(matrix):
    size = len(matrix)
    for i in range(size):
        pivot = max(range(i, size), key=lambda r: abs(matrix[r][i]))
        matrix[i], matrix[pivot] = matrix[pivot], matrix[i]
        matrix[i] = [value / matrix[i][i] for value in matrix[i]]
        for r in range(size):
            if r != i:
                factor = matrix[r][i]
                matrix[r] = [a - factor * b for a, b in zip(matrix[r], matrix[i])]
    return [row[-1] for row in matrix]


def fit(rows):
    """Least squares: station low = base + air * forecast air + ground * forecast ground + station offset."""
    stations = sorted({row["station"] for row in rows})
    xs = [[1, row["air_min"], row["ground_min"], *(float(row["station"] == s) for s in stations)] for row in rows]
    ys = [row["station_min_c"] for row in rows]
    size = len(xs[0])
    weights = solve([[sum(x[i] * x[j] for x in xs) + (SHRINK if i == j and i > 2 else 0) for j in range(size)]
                     + [sum(x[i] * y for x, y in zip(xs, ys))] for i in range(size)])
    base, air, ground, *offsets = (round(w, 3) for w in weights)
    return {"base": base, "air": air, "ground": ground, "stations": dict(zip(stations, offsets))}


def corrected(model, row):
    return (model["base"] + model["air"] * row["air_min"] + model["ground"] * row["ground_min"]
            + model["stations"].get(row["station"], 0))


def first_rule(row):
    """The app's original rule: calm, clear and (air at or below 2°C or ground at or below 0°C)."""
    return row["wind_mean"] < 8 and row["cloud_mean"] < 30 and (row["air_min"] <= 2 or row["ground_min"] <= 0)


def measure(rows, alerts):
    sent = [row for row in rows if alerts(row)]
    count = lambda group, limit: sum(row["station_min_c"] <= limit for row in group)
    return {"nights": len(rows), "alerts": len(sent), "alerts_on_frost_nights": count(sent, FROST_AIR_C),
            "frost_nights": count(rows, FROST_AIR_C), "severe_nights": count(rows, SEVERE_AIR_C),
            "severe_caught": count(sent, SEVERE_AIR_C)}


def mean_error(rows, guess):
    return round(sum(abs(guess(row) - row["station_min_c"]) for row in rows) / len(rows), 2)


if __name__ == "__main__":
    nights = load()
    train = [row for row in nights if row["winter"] != TEST_WINTER]
    test = [row for row in nights if row["winter"] == TEST_WINTER]

    # The cut-off is chosen inside the training winters only, each predicted by a model fitted on the other.
    unseen = []
    for winter in sorted({row["winter"] for row in train}):
        half = fit([row for row in train if row["winter"] != winter])
        unseen += [(corrected(half, row), row["station_min_c"]) for row in train if row["winter"] == winter]
    frost = [guess for guess, low in unseen if low <= FROST_AIR_C]
    for cutoff in CUTOFFS:
        share = sum(guess <= cutoff for guess in frost) / len(frost)
        print(f"training: cut-off {cutoff} catches {share:.0%} of {len(frost)} frost nights, "
              f"{sum(guess <= cutoff for guess, _ in unseen)} alerts")
    cutoff = next((c for c in CUTOFFS if sum(g <= c for g in frost) >= CATCH_AT_LEAST * len(frost)), CUTOFFS[-1])

    model = {**fit(train), "alert_at_c": cutoff}
    ours = lambda row: corrected(model, row) <= cutoff
    results = {
        "trained_on": len(train), "tested_on_winter": "2022-23", "alert_at_c": cutoff,
        "typical_error_c": {"forecast": mean_error(test, lambda row: row["air_min"]),
                            "corrected": mean_error(test, lambda row: corrected(model, row))},
        "first_rule": measure(test, first_rule), "corrected": measure(test, ours),
        "forecast_same_cutoff": measure(test, lambda row: row["air_min"] <= cutoff),
        "by_station": {s: {"first_rule": measure(group, first_rule), "corrected": measure(group, ours)}
                       for s in model["stations"]
                       if (group := [row for row in test if row["station"] == s])},
    }
    (HERE.parent / "src/pala/correction.json").write_text(json.dumps(model, indent=2) + "\n")
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(model)); print(json.dumps({k: v for k, v in results.items() if k != "by_station"}, indent=1))
    for s, r in results["by_station"].items():
        print(s, r["corrected"], "first rule caught", r["first_rule"]["severe_caught"])
    for row in test:
        if row["station"] in ("Churu", "Sikar", "Hisar", "Alwar", "Ganganagar") and "2023-01-13" <= row["night"] <= "2023-01-17":
            print(row["station"], row["night"], "forecast", row["air_min"], "ours", round(corrected(model, row), 1), "station", row["station_min_c"])
