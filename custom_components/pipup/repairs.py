"""Repair flows: a missing overlay permission, and allowing PiPup's own ADB key (2.2.0)."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.components.repairs import RepairsFlow
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from homeassistant.const import CONF_HOST

from .adb import AdbError, PiPupAdb
from .api import PiPupError, PiPupUnsupportedError
from .const import ISSUE_ADB_OWN_KEY

# long enough to walk to the TV's remote and press OK on "Allow debugging?"
OWN_KEY_AUTH_TIMEOUT = 30.0


class OverlayPermissionRepairFlow(RepairsFlow):
    """Walks the user to the screen where the overlay permission is granted.

    Home Assistant cannot grant it and neither can the app: `appops` is shell/system
    territory. What the app *can* do is put the right system screen on the TV, so the
    fix here is "press this, then pick up the remote" - and on devices that have no such
    screen (Fire OS answers those intents with do-nothing placeholders) the flow says so
    and hands over the adb command instead of pretending.
    """

    def __init__(self, entry_id: str) -> None:
        """Initialize the flow."""
        self._entry_id = entry_id

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ):
        """Start the flow."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ):
        """Ask the TV to show the overlay permission screen."""
        if user_input is None:
            return self.async_show_form(
                step_id="confirm", data_schema=vol.Schema({})
            )

        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None or entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")

        coordinator = entry.runtime_data
        try:
            await coordinator.client.fix_permission("overlay")
        except PiPupUnsupportedError:
            return self.async_abort(reason="use_adb")
        except PiPupError:
            return self.async_abort(reason="cannot_connect")

        # The permission is not granted yet - someone still has to confirm it on the TV.
        # Closing the issue here is fine: the coordinator raises it again on the next
        # poll if the device still reports the permission as missing.
        return self.async_create_entry(data={})


class AdbOwnKeyRepairFlow(RepairsFlow):
    """Gets "Allow debugging from this computer?" onto the TV for PiPup's own key (2.2.0).

    Until 2.1.x a TV could use the Android TV integration's ADB key. That key is not
    ha-pipup's to read, so the TV has to trust PiPup's own key once. Connecting with it
    is what makes Android ask; this flow connects and waits for the answer, so the user
    stands at the TV, presses the button and then "Always allow" + OK with the remote.
    """

    def __init__(self, entry_id: str) -> None:
        """Initialize the flow."""
        self._entry_id = entry_id

    async def async_step_init(self, user_input: dict[str, str] | None = None):
        """Start the flow."""
        return await self.async_step_connect()

    async def async_step_connect(self, user_input: dict[str, str] | None = None):
        """Connect with PiPup's own key and wait for the TV's answer."""
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None:
            return self.async_abort(reason="not_loaded")
        host = entry.data.get(CONF_HOST, "")
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                async with PiPupAdb(self.hass, host, dict(entry.options)) as adb:
                    await adb.connect(OWN_KEY_AUTH_TIMEOUT)
            except AdbError as err:
                errors["base"] = (
                    err.reason
                    if err.reason in ("cannot_connect", "not_authorized", "key_unreadable")
                    else "cannot_connect"
                )
            else:
                # PiPupAdb.connect already dropped the issue; the flow just ends
                return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="connect",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={"name": entry.title, "host": host},
        )


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create the flow for a repair issue."""
    entry_id = str((data or {}).get("entry_id", ""))
    if issue_id.startswith(f"{ISSUE_ADB_OWN_KEY}_"):
        return AdbOwnKeyRepairFlow(entry_id)
    return OverlayPermissionRepairFlow(entry_id)
