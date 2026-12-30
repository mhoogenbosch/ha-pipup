"""Sensors: current popup, popups on screen, popups shown counter, app uptime."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import PiPupCoordinator, popup_ids
from .entity import PiPupEntity
from .overlay_entities import async_add_sensors as async_add_overlay_sensors


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the PiPup sensors."""
    coordinator: PiPupCoordinator = entry.runtime_data
    entities: list[CoordinatorEntity] = [PiPupCurrentPopupSensor(coordinator, entry)]
    # Fields below need the fork app >= 0.2.3; add only when the app reports them.
    # app >= 0.24.0: several popups at once
    if "popups" in coordinator.data:
        entities.append(PiPupPopupsOnScreenSensor(coordinator, entry))
    if "popupsShown" in coordinator.data:
        entities.append(PiPupPopupsShownSensor(coordinator, entry))
    if "uptime" in coordinator.data:
        entities.append(PiPupUptimeSensor(coordinator, entry))
    if "version" in coordinator.data:
        entities.append(PiPupAppVersionSensor(coordinator, entry))
    async_add_entities(entities)
    async_add_overlay_sensors(coordinator.overlays, async_add_entities)


class PiPupCurrentPopupSensor(PiPupEntity, SensorEntity):
    """Shows the id of the popup on top (the newest one)."""

    _attr_translation_key = "current_popup"

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "current_popup")

    @property
    def native_value(self) -> str | None:
        """Return the popup id, 'naamloos' for id-less popups, or None."""
        if not self.coordinator.data.get("visible"):
            return None
        popup = self.coordinator.data.get("popup") or {}
        return popup.get("id") or "naamloos"

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose current-popup details plus the last *received* popup.

        `last_popup` (app >= 0.5.0) survives dismiss/expiry, so you can always
        see what was actually sent to this TV — id, position, duration, muted,
        media type/size, tts, buttons and how long ago it arrived. `popups` lists every
        popup id on screen, in stack order (app >= 0.24.0 keeps several up at once).
        """
        attrs: dict[str, Any] = {}
        if "popups" in self.coordinator.data:
            attrs["popups"] = popup_ids(self.coordinator.data)
        if popup := self.coordinator.data.get("popup"):
            attrs.update(
                {
                    "duration": popup.get("duration"),
                    "indefinite": popup.get("indefinite"),
                    "elapsed": popup.get("elapsed"),
                }
            )
        if last := self.coordinator.data.get("lastPopup"):
            attrs["last_popup"] = {
                "id": last.get("id"),
                "position": last.get("position"),
                "duration": last.get("duration"),
                "indefinite": last.get("indefinite"),
                "muted": last.get("muted"),
                "media": last.get("media"),
                "tts": last.get("tts"),
                "buttons": last.get("buttons"),
                "seconds_ago": last.get("secondsAgo"),
            }
        return attrs or None


class PiPupPopupsOnScreenSensor(PiPupEntity, SensorEntity):
    """How many popups are on the TV right now (app >= 0.24.0)."""

    _attr_translation_key = "popups_on_screen"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "popups_on_screen")

    @property
    def native_value(self) -> int:
        """Return the count."""
        return len(popup_ids(self.coordinator.data))


class PiPupPopupsShownSensor(PiPupEntity, SensorEntity):
    """Number of popups shown since the app started."""

    _attr_translation_key = "popups_shown"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "popups_shown")

    @property
    def native_value(self) -> int | None:
        """Return the counter."""
        return self.coordinator.data.get("popupsShown")


class PiPupUptimeSensor(PiPupEntity, SensorEntity):
    """App/service uptime in seconds (diagnostic)."""

    _attr_translation_key = "uptime"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "uptime")

    @property
    def native_value(self) -> int | None:
        """Return the uptime in seconds."""
        return self.coordinator.data.get("uptime")


class PiPupAppVersionSensor(PiPupEntity, SensorEntity):
    """Version of the PiPup app running on the TV (diagnostic).

    The update entity has it as an attribute and the device page as sw_version, but
    neither is usable in a template, a condition or a dashboard column as directly.
    """

    _attr_translation_key = "app_version"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: PiPupCoordinator, entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "app_version")

    @property
    def native_value(self) -> str | None:
        """Return the app version reported by the TV."""
        return self.coordinator.data.get("version")
