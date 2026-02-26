"""Test the sense_energy library's update_trend_data() and get_trend_data() using the Scale enum."""

from sense_energy import Senseable
from sense_energy.sense_api import Scale
import getpass
import json

email = input("Sense email: ")
password = getpass.getpass("Sense password: ")

sense = Senseable()
sense.authenticate(email, password)

# Update first
sense.update_trend_data()

# Now check what got populated
print("=== After update_trend_data ===")
attrs = [a for a in dir(sense) if not a.startswith('_') and not callable(getattr(sense, a))]
for a in sorted(attrs):
    val = getattr(sense, a)
    if val is not None:
        print(f"  {a} = {repr(val)[:200]}")

# Try get_trend_data after update
print("\n=== get_trend_data after update ===")
for scale in Scale:
    data = sense.get_trend_data(scale)
    if data is not None:
        print(f"\n{scale.name}:")
        print(json.dumps(data, indent=2, default=str)[:2000])
