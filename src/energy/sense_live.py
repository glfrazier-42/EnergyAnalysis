"""Live Sense Energy API access for device state snapshots.

Uses the sense_energy library to connect via websocket, grab one
real-time update, and return structured device state.  Designed for
short-lived cron invocations, not long-running connections.

Requires: pip install sense_energy
"""

from sense_energy import Senseable


def get_device_snapshot(email, password):
    """Connect to Sense, get a single real-time snapshot, and disconnect.

    Returns a dict of device_id -> device_state:
      {
        'category-vshp': {
          'id': 'category-vshp',
          'name': 'Heat Pump',
          'is_on': True,
          'watts': 2340.5,
        },
        ...
      }

    Devices that Sense knows about but are currently off will have
    is_on=False and watts=0.
    """
    sense = Senseable()
    sense.authenticate(email, password)
    sense.update_realtime()

    # Build set of currently-active device IDs and their wattage
    active = {}
    for d in (sense.active_devices or []):
        active[d['id']] = d.get('w', 0.0)

    # All discovered devices, annotated with on/off state
    snapshot = {}
    for d in (sense.devices or []):
        did = d['id']
        snapshot[did] = {
            'id': did,
            'name': d.get('name', did),
            'is_on': did in active,
            'watts': active.get(did, 0.0),
        }

    return snapshot


def get_total_power(email, password):
    """Return the current whole-house power draw in watts."""
    sense = Senseable()
    sense.authenticate(email, password)
    sense.update_realtime()
    return sense.active_power
