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
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import PiPupCoordinator, popup_ids, watch_keys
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
    # PiPup #119: one sensor per TV value the app follows
    if (keys := watch_keys(coordinator.data)) is not None:
        watched = [PiPupWatchSensor(coordinator, entry, key) for key in keys]
        entities.extend(watched)
        _remove_unwatched(hass, entry, {sensor.unique_id for sensor in watched})
    async_add_entities(entities)
    async_add_overlay_sensors(coordinator.overlays, async_add_entities)


def _remove_unwatched(hass: HomeAssistant, entry, watched: set[str | None]) -> None:
    """Remove the sensors of TV values that are no longer on the list."""
    registry = er.async_get(hass)
    prefix = f"{entry.unique_id or entry.entry_id}_watch_"
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id.startswith(prefix) and entity.unique_id not in watched:
            registry.async_remove(entity.entity_id)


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


class PiPupWatchSensor(PiPupEntity, SensorEntity):
    """A system property or settings key of the TV that the app follows (PiPup #119).

    The app pushes each change. Unknown while it is not set, or the TV does not let an app
    read it (the `error` attribute then says why, when the TV says so).
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: PiPupCoordinator, entry, key: str) -> None:
        """Initialize the sensor for one entry of the list, e.g. prop:sys.tcl.inputid."""
        super().__init__(coordinator, entry, f"watch_{key}")
        self._key = key
        self._attr_name = key.partition(":")[2]

    def _watch(self, part: str) -> Any:
        watch = self.coordinator.data.get("watch")
        return ((watch or {}).get(part) or {}).get(self._key)

    @property
    def native_value(self) -> str | None:
        """Return the value the TV reported; a state holds 255 characters."""
        value = self._watch("values")
        return None if value is None else str(value)[:255]

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Why the TV cannot read this key, when it says so."""
        error = self._watch("errors")
        return {"error": error} if error else None
