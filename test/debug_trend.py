"""Debug the Sense get_trend API: inspect signatures, try key patterns, and test various data accessors."""

from sense_energy import Senseable
import getpass
import json
import inspect

email = input("Sense email: ")
password = getpass.getpass("Sense password: ")

sense = Senseable()
sense.authenticate(email, password)

# Check the signature
print("=== get_trend signature ===")
print(inspect.signature(sense.get_trend))

# Try common key patterns
sense.update_trend_data()

for scale in ['DAY', 'WEEK', 'MONTH', 'YEAR']:
    for key in ['usage', 'consumption', 'production', 'from_grid']:
        try:
            trend = sense.get_trend(scale, key)
            print(f"\n=== {scale} / {key} ===")
            print(json.dumps(trend, indent=2, default=str)[:1500])
            break
        except Exception as e:
            pass

# Also try the trend_start attr
print(f"\n=== trend_start ===")
print(sense.trend_start)


# Check signatures
print("\n\n=== get_trend_data signature ===")
print(inspect.signature(sense.get_trend_data))

print("\n=== get_stat signature ===")
print(inspect.signature(sense.get_stat))

# Try get_trend_data with various args
print("\n=== get_trend_data('MONTH') ===")
try:
    data = sense.get_trend_data('MONTH')
    print(type(data))
    print(json.dumps(data, indent=2, default=str)[:3000])
except Exception as e:
    print(f"Error: {e}")

# Try get_stat
print("\n\n=== get_stat('MONTH') ===")
try:
    data = sense.get_stat('MONTH')
    print(type(data))
    print(json.dumps(data, indent=2, default=str)[:3000])
except Exception as e:
    print(f"Error: {e}")


# List the Scale enum values
print("\n\n=== Scale values ===")
for s in scale:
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
