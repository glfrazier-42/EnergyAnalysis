"""Post messages to Discord via webhook.

Discord webhooks accept a simple JSON POST — no bot token or library needed.
The webhook URL is stored in `pass` as discord/<channel-name>.

Usage:
    from energy.discord import post_alert, format_device_event

    post_alert(webhook_url, "Heat Pump turned ON at 2340W")
"""

import json
import urllib.request
import urllib.error
from datetime import datetime


class DiscordError(Exception):
    """Raised when a Discord webhook POST fails."""


def post_alert(webhook_url, message):
    """Post a plain-text message to a Discord webhook.

    Args:
        webhook_url: the full Discord webhook URL
        message: text to post (max 2000 chars, Discord limit)

    Raises:
        DiscordError: if the POST fails
    """
    payload = json.dumps({'content': message[:2000]}).encode('utf-8')
    req = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status not in (200, 204):
                raise DiscordError(f"Discord returned HTTP {resp.status}")
    except urllib.error.URLError as e:
        raise DiscordError(f"Discord webhook failed: {e}")


def format_device_event(device_name, event_type, watts=None, sense_id=None,
                         status=None):
    """Format a device state-change event as a human-readable Discord message.

    Args:
        device_name: the device name (Sense or verified)
        event_type: one of 'on', 'off', 'new', 'wattage_change'
        watts: current wattage (if on)
        sense_id: Sense device ID
        status: inventory status ('verify', 'verified', 'investigate', etc.)

    Returns:
        A formatted string.
    """
    now = datetime.now().strftime('%H:%M')
    tag = ''
    if status and status in ('verify', 'investigate', 'missing'):
        tag = f' ⚠️ [{status}]'

    if event_type == 'on':
        w = f' at {watts:.0f}W' if watts else ''
        return f"🔌 **{device_name}** turned ON{w}{tag} ({now})"
    elif event_type == 'off':
        w = f' (was {watts:.0f}W)' if watts else ''
        return f"⭕ **{device_name}** turned OFF{w}{tag} ({now})"
    elif event_type == 'new':
        w = f' at {watts:.0f}W' if watts else ''
        return f"🆕 **{device_name}** — new device detected{w} (id: {sense_id}) ({now})"
    elif event_type == 'wattage_change':
        w = f' now at {watts:.0f}W' if watts else ''
        return f"📊 **{device_name}** wattage changed{w}{tag} ({now})"
    else:
        return f"❓ **{device_name}** — {event_type}{tag} ({now})"
