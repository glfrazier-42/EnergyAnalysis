"""Pull monthly energy data from Sense API and save per-month JSON files with daily kWh totals."""

from sense_energy import Senseable
import getpass
import json

email = input("Sense email: ")
password = getpass.getpass("Sense password: ")

sense = Senseable()
sense.authenticate(email, password)

base_url = f"https://api.sense.com/apiservice/api/v1/app/history/trends?monitor_id={sense.sense_monitor_id}"

# Pull monthly view for Jan and Feb - should give daily totals
for month in ['2025-12-01T00:00:00', '2026-01-01T00:00:00', '2026-02-01T00:00:00']:
    url = f"{base_url}&scale=MONTH&start={month}"
    resp = sense.s.get(url, headers=sense.headers, timeout=10)
    if resp.status_code == 200:
        data = resp.json()
        # Just print the summary, not all the device detail
        print(f"\n=== {month} ===")
        print(f"Steps: {data['steps']}")
        print(f"Start: {data['start']}")
        print(f"End: {data['end']}")
        print(f"Total consumption: {data['consumption']['total']:.1f} kWh")
        print(f"Daily totals: {[round(x, 1) for x in data['consumption']['totals']]}")
        print(f"Number of devices: {len(data['consumption']['devices'])}")
        
        # Save the full data
        with open(f"sense_month_{month[:7]}.json", "w") as f:
            json.dump(data, f, indent=2)
        print(f"Full data saved to sense_month_{month[:7]}.json")
