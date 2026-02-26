"""Load and parse Sense Energy monthly JSON files into date-indexed daily records."""

import json
from datetime import datetime, timedelta
from pathlib import Path


def load_month_file(filepath):
    """Load a single Sense monthly JSON file.

    Returns a list of dicts: [{'date': 'YYYY-MM-DD', 'kwh': float}, ...]
    Dates are derived from the 'start' field in the JSON, not the filename.
    """
    with open(filepath) as f:
        data = json.load(f)

    # Parse start date — Sense expresses midnight local time in UTC.
    # EDT: "2025-11-01T04:00:00.000Z" → 4am UTC → UTC date is still Nov 1
    # EST: "2026-01-01T05:00:00.000Z" → 5am UTC → UTC date is still Jan 1
    # Since midnight ET is always 4-5am UTC, the UTC date equals the local date.
    start_str = data['start']
    start_utc = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
    start_date = start_utc.date()

    daily_kwh = data['consumption']['totals']
    steps = data['steps']

    records = []
    for i in range(steps):
        day = start_date + timedelta(days=i)
        records.append({
            'date': day.isoformat(),
            'kwh': daily_kwh[i],
        })

    return records


def load_month_file_with_devices(filepath):
    """Load a Sense monthly JSON file including per-device breakdowns.

    Returns (daily_records, device_daily) where:
      - daily_records: [{'date': str, 'kwh': float}, ...]
      - device_daily: {device_name: [{'date': str, 'kwh': float}, ...]}
    """
    with open(filepath) as f:
        data = json.load(f)

    start_str = data['start']
    start_utc = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
    start_date = start_utc.date()
    steps = data['steps']

    dates = [(start_date + timedelta(days=i)).isoformat() for i in range(steps)]

    daily_records = [
        {'date': dates[i], 'kwh': data['consumption']['totals'][i]}
        for i in range(steps)
    ]

    device_daily = {}
    for device in data['consumption'].get('devices', []):
        name = device.get('name', device.get('id', 'unknown'))
        totals = device.get('history', [])
        if len(totals) == steps:
            device_daily[name] = [
                {'date': dates[i], 'kwh': totals[i]}
                for i in range(steps)
            ]

    return daily_records, device_daily


def load_all_months(data_dir):
    """Load all sense_month_*.json files from a directory.

    Returns a sorted list of daily records spanning all months, deduplicated by date.
    """
    data_path = Path(data_dir)
    all_records = {}

    for f in sorted(data_path.glob('sense_month_*.json')):
        records = load_month_file(f)
        for rec in records:
            all_records[rec['date']] = rec['kwh']

    return [
        {'date': d, 'kwh': all_records[d]}
        for d in sorted(all_records.keys())
    ]
