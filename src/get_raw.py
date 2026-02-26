"""Probe the Sense trends API directly with various date formats and scales to discover working endpoints."""

from sense_energy import Senseable
import getpass
import json
from datetime import datetime, timedelta

email = input("Sense email: ")
password = getpass.getpass("Sense password: ")

sense = Senseable()
sense.authenticate(email, password)
sense.update_trend_data()

# Try different date formats and scales
base_url = f"https://api.sense.com/apiservice/api/v1/app/history/trends?monitor_id={sense.sense_monitor_id}"

# Try February 1st
for fmt in ['2026-02-01T00:00:00', '2026-02-01', '2026-02-01T00:00:00.000Z']:
    for scale in ['DAY', 'WEEK', 'MONTH']:
        url = f"{base_url}&scale={scale}&start={fmt}"
        try:
            resp = sense.s.get(url, headers=sense.headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                print(f"\n=== scale={scale}, start={fmt} ===")
                print(json.dumps(data, indent=2, default=str)[:3000])
                break
        except Exception as e:
            print(f"Error: {e}")
    else:
        continue
    break
