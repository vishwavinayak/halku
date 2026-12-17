"""Pilot towns. Each has its own weather station, so its correction comes from real readings there.

Coordinates are the station's, the same point the correction was learned at.
"""

VILLAGES = {
    "churu": {"name": "Churu", "name_hi": "चूरू", "district": "Churu, Rajasthan", "lat": 28.25, "lon": 74.917, "station": "Churu"},
    "sikar": {"name": "Sikar", "name_hi": "सीकर", "district": "Sikar, Rajasthan", "lat": 27.617, "lon": 75.133, "station": "Sikar"},
    "hisar": {"name": "Hisar", "name_hi": "हिसार", "district": "Hisar, Haryana", "lat": 29.167, "lon": 75.733, "station": "Hisar"},
    "alwar": {"name": "Alwar", "name_hi": "अलवर", "district": "Alwar, Rajasthan", "lat": 27.5, "lon": 76.583, "station": "Alwar"},
    "ganganagar": {"name": "Sri Ganganagar", "name_hi": "श्रीगंगानगर", "district": "Sri Ganganagar, Rajasthan", "lat": 29.917, "lon": 73.917, "station": "Ganganagar"},
}
