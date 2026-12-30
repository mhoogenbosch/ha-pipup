"""Binary sensors: popup visible, screen on."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import PiPupCoordinator, popup_ids
from .entity import PiPupEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the PiPup binary sensors."""
    coordinator: PiPupCoordinator = entry.runtime_data
    entities = [
        PiPupPopupSensor(coordinator, entry),
        PiPupConnectivitySensor(coordinator, entry),
    ]
    # Needs the fork app >= 0.2.3.
    if "screenOn" in coordinator.data:
        entities.append(PiPupScreenSensor(coordinator, entry))
    # Needs the fork app >= 0.7.0.
    if isinstance(coordinator.data.get("permissions"), dict):
        entities.append(PiPupPermissionSensor(coordinator, entry))
    async_add_entities(entities)


class PiPupPopupSensor(PiPupEntity, BinarySensorEntity):
    """On when a popup is visible on the device."""

    _attr_translation_key = "popup"

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "popup")

    @property
    def is_on(self) -> bool | None:
        """Return True when a popup is visible; unknown when unreachable."""
        if not self.coordinator.online:
            return None
        return bool(self.coordinator.data.get("visible"))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose popup details of the top popup, plus every popup id on screen."""
        popup = self.coordinator.data.get("popup")
        if not popup:
            return None
        return {
            "popup_id": popup.get("id"),
            "duration": popup.get("duration"),
            "indefinite": popup.get("indefinite"),
            "elapsed": popup.get("elapsed"),
            "popups": popup_ids(self.coordinator.data),
        }


class PiPupScreenSensor(PiPupEntity, BinarySensorEntity):
    """On when the TV screen is on/interactive."""

    _attr_translation_key = "screen"
    _attr_device_class = BinarySensorDeviceClass.POWER

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "screen")

    @property
    def is_on(self) -> bool | None:
        """Return True when the screen is interactive; unknown when unreachable."""
        if not self.coordinator.online:
            return None
        value = self.coordinator.data.get("screenOn")
        return bool(value) if value is not None else None


class PiPupPermissionSensor(PiPupEntity, BinarySensorEntity):
    """Problem sensor: on when the app misses a permission it needs (app >= 0.7.0).

    Worth an entity because this failure is otherwise invisible: without the overlay
    app-op the TV accepts every popup with HTTP 200 and simply shows nothing. The
    app-ops also reset on each reinstall, so this can come back after an update.
    """

    _attr_translation_key = "permissions"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "permissions")

    @property
    def _permissions(self) -> dict[str, Any]:
        value = self.coordinator.data.get("permissions")
        return value if isinstance(value, dict) else {}

    @property
    def is_on(self) -> bool | None:
        """Return True when a required permission is missing."""
        if not self.coordinator.online:
            return None
        complete = self._permissions.get("complete")
        return not complete if complete is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose each grant separately.

        ``auto_start`` is None on every device without TCL's vendor app-op; that is
        "not applicable", not a missing grant, and it is deliberately not part of
        the problem state.
        """
        permissions = self._permissions
        fixable = permissions.get("fixable")
        return {
            # which of these the TV can hand to the user on screen (app >= 0.8.0);
            # the rest needs adb, so a controller should not offer a button for them
            "fixable_on_tv": (
                sorted(k for k, v in fixable.items() if v)
                if isinstance(fixable, dict)
                else None
            ),
            "overlay": permissions.get("overlay"),
            "install_packages": permissions.get("installPackages"),
            "auto_start": permissions.get("autoStart"),
            "device_admin": permissions.get("deviceAdmin"),
            "accessibility": permissions.get("accessibility"),
        }


class PiPupConnectivitySensor(PiPupEntity, BinarySensorEntity):
    """On when the PiPup server on the TV answers /state polls.

    FireTV sticks cut their network in standby, so this doubles as a
    wake/sleep signal — automate on the off→on edge instead of on
    entities becoming unavailable.
    """

    _attr_translation_key = "connectivity"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "connectivity")

    @property
    def is_on(self) -> bool:
        """Return True when the device answered the last poll."""
        return self.coordinator.online
