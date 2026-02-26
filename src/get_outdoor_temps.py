"""Fetch daily outdoor temperatures for Highland, MD from Open-Meteo historical archive API."""

import requests
import json

# Highland, MD (20777)
url = "https://archive-api.open-meteo.com/v1/archive"
params = {
    "latitude": 39.18,
    "longitude": -76.96,
    "daily": "temperature_2m_max,temperature_2m_min,temperature_2m_mean",
    "temperature_unit": "fahrenheit",
    "timezone": "America/New_York",
    "start_date": "2025-11-01",
    "end_date": "2026-02-25"
}

resp = requests.get(url, params=params)
data = resp.json()

with open("data/temps_highland_md.json", "w") as f:
    json.dump(data, f, indent=2)

# Quick preview
for i in range(5):
    date = data["daily"]["time"][i]
    tmin = data["daily"]["temperature_2m_min"][i]
    tmax = data["daily"]["temperature_2m_max"][i]
    tmean = data["daily"]["temperature_2m_mean"][i]
    print(f"{date}: low={tmin:.1f}°F  high={tmax:.1f}°F  mean={tmean:.1f}°F")

print(f"\n...{len(data['daily']['time'])} days total")
