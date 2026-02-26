"""Explore the Sense API: list discovered devices, usage data, and trend data at various scales."""

from sense_energy import Senseable
import getpass
import json

email = input("Sense email: ")
password = getpass.getpass("Sense password: ")

sense = Senseable()
sense.authenticate(email, password)

# Device names
print("=== Discovered Devices ===")
devices = sense.get_discovered_device_names()
print(json.dumps(devices, indent=2, default=str))

# Try get_all_usage_data
print("\n=== All Usage Data ===")
try:
    usage = sense.get_all_usage_data()
    print(type(usage))
    print(json.dumps(usage, indent=2, default=str)[:2000])
except Exception as e:
    print(f"Error: {e}")

# Try get_trend with different scales
for scale in ['DAY', 'WEEK', 'MONTH', 'YEAR']:
    print(f"\n=== Trend: {scale} ===")
    try:
        trend = sense.get_trend(scale)
        print(json.dumps(trend, indent=2, default=str)[:1000])
    except Exception as e:
        print(f"Error: {e}")
