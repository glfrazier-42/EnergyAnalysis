"""Enumerate the Scale enum values from sense_energy and test get_trend_data with each."""

from sense_energy import Senseable
from sense_energy.sense_api import Scale
import getpass
import json

email = input("Sense email: ")
password = getpass.getpass("Sense password: ")

sense = Senseable()
sense.authenticate(email, password)

# List the Scale enum values
print("=== Scale values ===")
for s in Scale:
    print(f"  {s.name} = {s.value}")

# Try get_trend_data with proper enum
for scale in Scale:
    print(f"\n=== get_trend_data({scale.name}) ===")
    try:
        data = sense.get_trend_data(scale)
        print(type(data))
        print(json.dumps(data, indent=2, default=str)[:2000])
        break  # just show the first one that works
    except Exception as e:
        print(f"Error: {e}")
