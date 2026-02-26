"""Load and parse Open-Meteo weather JSON into date-indexed daily temperature records."""

import json
from pathlib import Path


def load_weather_file(filepath):
    """Load an Open-Meteo daily weather JSON file.

    Returns a list of dicts:
      [{'date': 'YYYY-MM-DD', 'temp_min': float, 'temp_max': float, 'temp_mean': float}, ...]
    Temperatures are in whatever unit the file was requested with (expected: °F).
    """
    with open(filepath) as f:
        data = json.load(f)

    daily = data['daily']
    records = []
    for i in range(len(daily['time'])):
        records.append({
            'date': daily['time'][i],
            'temp_min': daily['temperature_2m_min'][i],
            'temp_max': daily['temperature_2m_max'][i],
            'temp_mean': daily['temperature_2m_mean'][i],
        })

    return records


def load_weather_as_dict(filepath):
    """Load weather data as a dict keyed by date string for fast lookup."""
    records = load_weather_file(filepath)
    return {r['date']: r for r in records}
