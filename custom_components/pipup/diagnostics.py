"""Diagnostics for the PiPup integration."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import REDACTED, async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_PUSH_WEBHOOK_ID, CONF_SCREEN_TOKEN
from .coordinator import PiPupCoordinator

# The push webhook id is the secret the app needs to post state into HA; the screen
# token is the one HA needs to get a picture of the screen (1.33.0).
TO_REDACT = {CONF_PUSH_WEBHOOK_ID, CONF_SCREEN_TOKEN}


def _without_watched_values(state: dict[str, Any]) -> dict[str, Any]:
    """The state with only whether each watched TV value is set (PiPup #119).

    The user picks those values, and this file goes into public issues.
    """
    watch = state.get("watch")
    if not isinstance(watch, dict) or not isinstance(watch.get("values"), dict):
        return state
    values = {k: None if v is None else REDACTED for k, v in watch["values"].items()}
    return {**state, "watch": {**watch, "values": values}}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator: PiPupCoordinator = entry.runtime_data
    return {
        "entry": {
            "title": entry.title,
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "state": _without_watched_values(coordinator.data),
        "last_update_success": coordinator.last_update_success,
        # the last time lost grants were set back over ADB, and how it ended
        "last_regrant": coordinator.last_regrant,
        # Fetched live (app >= 0.9.0): per permission which activity resolves its
        # settings screen, whether that is a vendor placeholder, whether a background
        # activity launch is allowed at all, and how the last fix attempt ended. This is
        # the file to attach to a "the fix button does nothing" report.
        "permission_diagnose": await coordinator.client.diagnose(),
    }
