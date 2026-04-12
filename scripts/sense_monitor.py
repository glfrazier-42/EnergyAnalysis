#!/usr/bin/env python3
"""Sense device monitor — cron agent for device state tracking.

Connects to Sense, compares device states to the previous snapshot,
and posts changes to Discord.  Designed to be invoked every N minutes
by cron.

State is maintained in a CSV file at SCRATCH_DIR/sense_state.csv.
The device inventory at DATA_DIR/device_inventory.csv provides
verification status used to decide which events are alert-worthy.

Requires PYTHONPATH to include both:
  - EnergyAnalysis/src   (energy.sense_live, energy.discord)
  - PracticalClaude/src  (credentials)

pass entries required:
  - sense/email
  - sense/password
  - discord/energy-webhook

Usage:
  # One-shot (cron calls this)
  python scripts/sense_monitor.py

  # Dry run — print alerts to stdout, don't post to Discord
  python scripts/sense_monitor.py --dry-run

Crontab example (every 5 minutes):
  */5 * * * * cd /home/pi/CLAUDE/EnergyAnalysis && \
    PYTHONPATH=src:/home/pi/CLAUDE/PracticalClaude/src \
    python scripts/sense_monitor.py >> logs/sense_monitor.log 2>&1
"""

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from credentials import get_sense_credentials, get_discord_webhook, CredentialError
from energy.sense_live import get_device_snapshot
from energy.discord import post_alert, format_device_event, DiscordError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / 'data'
SCRATCH_DIR = PROJECT_ROOT / 'scratch'
STATE_FILE = SCRATCH_DIR / 'sense_state.csv'
INVENTORY_FILE = DATA_DIR / 'device_inventory.csv'
LOG_DIR = PROJECT_ROOT / 'logs'

STATE_FIELDS = ['sense_id', 'name', 'was_on', 'last_watts',
                'last_seen_on', 'last_seen_off', 'last_check']


def load_state():
    """Load previous device state from CSV.  Returns dict of id -> row dict."""
    if not STATE_FILE.exists():
        return {}
    state = {}
    with open(STATE_FILE, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            row['was_on'] = row['was_on'].lower() == 'true'
            row['last_watts'] = float(row['last_watts'] or 0)
            state[row['sense_id']] = row
    return state


def save_state(state):
    """Write device state to CSV."""
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=STATE_FIELDS)
        writer.writeheader()
        for row in sorted(state.values(), key=lambda r: r['sense_id']):
            writer.writerow(row)


def load_inventory():
    """Load device inventory CSV.  Returns dict of sense_id -> row dict.

    Only rows with a non-empty sense_id are indexed.
    """
    if not INVENTORY_FILE.exists():
        return {}
    inv = {}
    with open(INVENTORY_FILE, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            sid = row.get('sense_id', '').strip()
            if sid:
                inv[sid] = row
    return inv


def should_alert(sense_id, inventory):
    """Decide whether a state change for this device warrants a Discord alert.

    Alert for:
      - Devices not in inventory at all
      - Devices with status: verify, investigate, missing
      - The 'unknown' aggregate bucket (always interesting)
    Don't alert for:
      - Devices with status: verified (unless it's a novel event — that's agent 2)
      - always_on (it's always on, changes are noise)
    """
    if sense_id == 'always_on':
        return False

    entry = inventory.get(sense_id)
    if entry is None:
        return True  # not in inventory at all

    status = entry.get('status', '').strip().lower()
    return status in ('verify', 'investigate', 'missing', '')


def compute_events(old_state, snapshot, inventory):
    """Compare old state to new snapshot and produce a list of events.

    Each event is a dict:
      {'sense_id': str, 'name': str, 'event': str, 'watts': float,
       'status': str}
    """
    now_iso = datetime.now().isoformat(timespec='seconds')
    events = []
    new_state = {}

    for did, dev in snapshot.items():
        old = old_state.get(did)
        inv = inventory.get(did, {})
        status = inv.get('status', 'unknown')
        display_name = inv.get('verified_name') or dev['name']

        if old is None:
            # Brand new device ID — never seen before
            events.append({
                'sense_id': did,
                'name': display_name,
                'event': 'new',
                'watts': dev['watts'],
                'status': status,
            })
            new_state[did] = {
                'sense_id': did,
                'name': dev['name'],
                'was_on': dev['is_on'],
                'last_watts': dev['watts'],
                'last_seen_on': now_iso if dev['is_on'] else '',
                'last_seen_off': '' if dev['is_on'] else now_iso,
                'last_check': now_iso,
            }
        else:
            was_on = old['was_on']
            is_on = dev['is_on']

            if not was_on and is_on:
                events.append({
                    'sense_id': did,
                    'name': display_name,
                    'event': 'on',
                    'watts': dev['watts'],
                    'status': status,
                })
            elif was_on and not is_on:
                events.append({
                    'sense_id': did,
                    'name': display_name,
                    'event': 'off',
                    'watts': old['last_watts'],
                    'status': status,
                })

            new_state[did] = {
                'sense_id': did,
                'name': dev['name'],
                'was_on': is_on,
                'last_watts': dev['watts'],
                'last_seen_on': now_iso if is_on and not was_on else old.get('last_seen_on', ''),
                'last_seen_off': now_iso if not is_on and was_on else old.get('last_seen_off', ''),
                'last_check': now_iso,
            }

    return events, new_state


def main():
    parser = argparse.ArgumentParser(description='Sense device state monitor')
    parser.add_argument('--dry-run', action='store_true',
                        help='Print alerts to stdout instead of posting to Discord')
    args = parser.parse_args()

    LOG_DIR.mkdir(exist_ok=True)

    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{now}] sense_monitor starting")

    # Load previous state and inventory
    old_state = load_state()
    inventory = load_inventory()
    print(f"  State: {len(old_state)} devices, Inventory: {len(inventory)} entries")

    # Get credentials
    try:
        email, password = get_sense_credentials()
    except CredentialError as e:
        print(f"  FATAL: {e}", file=sys.stderr)
        sys.exit(1)

    webhook_url = None
    if not args.dry_run:
        try:
            webhook_url = get_discord_webhook()
        except CredentialError as e:
            print(f"  WARNING: No Discord webhook — falling back to stdout: {e}",
                  file=sys.stderr)
            args.dry_run = True

    # Get live snapshot from Sense
    try:
        snapshot = get_device_snapshot(email, password)
    except Exception as e:
        print(f"  FATAL: Sense connection failed: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"  Snapshot: {len(snapshot)} devices, "
          f"{sum(1 for d in snapshot.values() if d['is_on'])} on")

    # Compute events
    events, new_state = compute_events(old_state, snapshot, inventory)

    # Filter to alertable events
    alerts = [e for e in events if should_alert(e['sense_id'], inventory)]

    if alerts:
        print(f"  {len(alerts)} alert(s):")
        for a in alerts:
            msg = format_device_event(
                a['name'], a['event'],
                watts=a['watts'],
                sense_id=a['sense_id'],
                status=a['status'],
            )
            print(f"    {msg}")
            if not args.dry_run and webhook_url:
                try:
                    post_alert(webhook_url, msg)
                except DiscordError as e:
                    print(f"    Discord post failed: {e}", file=sys.stderr)
    else:
        print("  No alertable changes.")

    # Save state
    save_state(new_state)
    print(f"  State saved: {len(new_state)} devices")

    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{now}] sense_monitor done\n")


if __name__ == '__main__':
    main()
