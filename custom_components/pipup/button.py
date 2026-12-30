"""Button: dismiss the visible popup."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import PiPupError, PiPupUnsupportedError
from .coordinator import PiPupCoordinator
from .entity import PiPupEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the buttons."""
    coordinator: PiPupCoordinator = entry.runtime_data
    buttons: list[ButtonEntity] = [
        PiPupDismissButton(coordinator, entry),
        PiPupSyncButton(coordinator, entry),
        PiPupReloadButton(coordinator, entry),
    ]
    # Needs the fork app >= 0.8.0.
    if isinstance((coordinator.data.get("permissions") or {}).get("fixable"), dict):
        buttons.append(PiPupPermissionScreenButton(coordinator, entry))
        buttons.append(PiPupFixInstallButton(coordinator, entry))
    async_add_entities(buttons)


class PiPupDismissButton(PiPupEntity, ButtonEntity):
    """Takes every popup off the TV."""

    _attr_translation_key = "dismiss"

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the button."""
        super().__init__(coordinator, entry, "dismiss")

    async def async_press(self) -> None:
        """Dismiss every popup on the TV."""
        try:
            await self.coordinator.client.cancel(all_popups=True)
        except PiPupError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_refresh_soon()


class PiPupSyncButton(PiPupEntity, ButtonEntity):
    """Reads /state now and re-sends the push webhook to the app.

    With push (app >= 0.24.0) nothing polls: this is the one way to pull the TV's
    state on demand, e.g. after the app was reinstalled and lost its webhook.
    """

    _attr_translation_key = "sync"

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the button."""
        super().__init__(coordinator, entry, "sync")

    async def async_press(self) -> None:
        """Pull the TV's state."""
        await self.coordinator.async_sync()
        if not self.coordinator.online:
            raise HomeAssistantError(f"{self.coordinator.client.host} did not answer")


class PiPupPermissionScreenButton(PiPupEntity, ButtonEntity):
    """Puts PiPup's permission screen on the TV (app >= 0.8.0).

    The app cannot grant its own app-ops - that is shell territory - but it can walk
    someone to the exact screen, which beats telling a person holding a remote to go
    find an adb prompt. The TV is woken first, and where a device has no such screen
    (Fire OS answers those intents with do-nothing placeholders) the app shows the adb
    command instead.
    """

    _attr_translation_key = "permission_screen"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the button."""
        super().__init__(coordinator, entry, "permission_screen")

    async def async_press(self) -> None:
        """Show the permission screen on the TV."""
        try:
            await self.coordinator.client.fix_permission()
        except PiPupUnsupportedError as err:
            raise HomeAssistantError(f"{self.entity_id}: {err}") from err
        except PiPupError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_refresh_soon()


class PiPupFixInstallButton(PiPupEntity, ButtonEntity):
    """Fix the self-update (install-unknown-apps) permission on the TV (app >= 0.8.0).

    A dedicated button because this is the permission people trip over most: `adb
    install -r` resets it every time. Pressing it asks the app to open the system's
    "install unknown apps" screen. Neither HA nor the app can *grant* the app-op
    (shell/system only), so on a device that has put it into a blocked state - a TCL
    Smart TV Pro reported it as `errored`, the screen opens but the toggle will not
    stick - the app answers 501 and the error carries the exact adb command instead of
    pretending the press did something.
    """

    _attr_translation_key = "fix_install"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the button."""
        super().__init__(coordinator, entry, "fix_install")

    async def async_press(self) -> None:
        """Open the install-permission screen on the TV, or surface the adb command."""
        try:
            await self.coordinator.client.fix_permission("install")
        except PiPupUnsupportedError as err:
            raise HomeAssistantError(f"{self.entity_id}: {err}") from err
        except PiPupError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_refresh_soon()


class PiPupReloadButton(PiPupEntity, ButtonEntity):
    """Reload this TV's entry, as Settings → Devices & services → ⋮ → Reload does (#53).

    Handy on the device page after a TV was reset or moved. It does not load new code:
    after a HACS update of ha-pipup itself Home Assistant still needs a restart.
    """

    _attr_translation_key = "reload"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the button."""
        super().__init__(coordinator, entry, "reload")
        self._entry = entry

    async def async_press(self) -> None:
        """Schedule the reload: it unloads this button too, so don't wait for it here."""
        self.hass.config_entries.async_schedule_reload(self._entry.entry_id)
