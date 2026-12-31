"""The PiPup integration: popups on Android TV via the PiPup fork."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .adb import async_close_key_connection
from .api import PiPupClient, PiPupError
from .const import (  # noqa: F401
    CONF_NAME_SUFFIX,
    CONF_NAME_SUFFIX_APPLIED,
    CONF_OVERLAY_PAGES,
    CONF_OVERLAY_POPUP_ID,
    CONF_PUSH_WEBHOOK_ID,
    CONF_SCAN_INTERVAL,
    CONF_UPDATE_SOURCE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UPDATE_SOURCE,
    DOMAIN,
    ISSUE_ADB_OWN_KEY,
    ISSUE_OTHER_APP,
    ISSUE_REGRANT_STOPPED,
    LEGACY_ADB_KEY_ANDROIDTV,
    LEGACY_CONF_ADB_KEY,
)
from .coordinator import PiPupCoordinator, popup_ids, regrant_options, watch_keys
from .overlay import OverlayManager, overlay_store, overlay_subentries
from .parent import async_link_parent, async_track_parent
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.MEDIA_PLAYER,
    Platform.NOTIFY,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
    Platform.UPDATE,
]

type PiPupConfigEntry = ConfigEntry[PiPupCoordinator]

# There is no YAML configuration: async_setup only registers the domain-wide actions,
# and every device comes from a config entry.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register domain-wide actions."""
    await async_setup_services(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Bring an older config entry up to date.

    1.2 (2.2.0): the `adb_key` option is gone and ADB always signs with PiPup's own
    key. Another integration's key material is not ours to read (HACS review), so a TV
    that trusted the Android TV integration's key has to allow PiPup's own key once:
    that TV gets a repair that puts the "Allow debugging?" prompt on its screen.
    """
    if entry.version > 1:
        return False  # a newer major version than this code knows
    if entry.minor_version < 2:
        options = dict(entry.options)
        used_androidtv = options.pop(LEGACY_CONF_ADB_KEY, None) == LEGACY_ADB_KEY_ANDROIDTV
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
        if used_androidtv:
            async_create_own_key_issue(hass, entry)
        _LOGGER.debug(
            "PiPup %s: migrated to 1.2 (adb_key option removed%s)",
            entry.title, ", repair raised" if used_androidtv else "",
        )
    return True


@callback
def async_create_own_key_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Ask for PiPup's own ADB key to be allowed on this TV (2.2.0)."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_ADB_OWN_KEY}_{entry.entry_id}",
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_ADB_OWN_KEY,
        translation_placeholders={"name": entry.title, "host": entry.data.get(CONF_HOST, "")},
        data={"entry_id": entry.entry_id},
        learn_more_url="https://github.com/mhoogenbosch/ha-pipup#upgrading-to-220",
    )


async def async_setup_entry(hass: HomeAssistant, entry: PiPupConfigEntry) -> bool:
    """Set up a PiPup device from a config entry."""
    coordinator = PiPupCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    # app >= 0.2.5 reports a stable device id: adopt it as the entry unique_id
    # (must happen before the platforms build their entity unique_ids)
    _async_migrate_unique_id(hass, entry, coordinator.data.get("id"))

    entry.runtime_data = coordinator
    # app >= 0.24.0: push instead of the timed poll
    await coordinator.async_setup_push()
    entry.async_on_unload(coordinator.async_teardown_push)
    await coordinator.async_apply_app_settings()
    coordinator.applied_update_source = (
        entry.options.get(CONF_UPDATE_SOURCE) or DEFAULT_UPDATE_SOURCE
    )
    coordinator.applied_watch = watch_keys(coordinator.data) or []
    coordinator.overlays = OverlayManager(hass, entry, coordinator)
    await coordinator.overlays.async_setup()
    coordinator.applied_pages = entry.options.get(CONF_OVERLAY_PAGES)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _async_apply_name_suffix(hass, entry)
    _async_track_sw_version(hass, entry, coordinator)
    async_track_parent(hass, entry)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


def _async_track_sw_version(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: PiPupCoordinator
) -> None:
    """Keep the device's firmware, model and manufacturer in sync with the app.

    DeviceInfo is only written when entities are added, so after a self-update
    (app >= 0.6.0 updates itself while HA keeps running) the device page kept
    showing the old version until the entry happened to be reloaded. Watch the
    coordinator instead and write the new values straight to the registry.

    Model and manufacturer ride along for a nastier reason: if an entry ever polled
    the wrong TV (see the mDNS hostname collision in config_flow), the registry kept
    that TV's hardware on the device page long after the address was corrected.
    """
    identifier = (DOMAIN, entry.unique_id or entry.entry_id)
    last_seen: dict[str, str | None] = {}

    @callback
    def _sync() -> None:
        data = coordinator.data or {}
        device_info = data.get("device") or {}
        wanted = {
            "sw_version": data.get("version"),
            "model": device_info.get("model"),
            "manufacturer": device_info.get("manufacturer"),
        }
        wanted = {k: v for k, v in wanted.items() if v}
        if not wanted or wanted == last_seen:
            return
        registry = dr.async_get(hass)
        device = _async_get_own_device(registry, identifier, entry.entry_id)
        if device is not None:
            changed = {
                k: v for k, v in wanted.items() if getattr(device, k, None) != v
            }
            if changed:
                registry.async_update_device(device.id, **changed)
        last_seen.update(wanted)

    _sync()
    entry.async_on_unload(coordinator.async_add_listener(_sync))


@callback
def _async_get_own_device(
    registry: dr.DeviceRegistry, identifier: tuple[str, str], entry_id: str
) -> dr.DeviceEntry | None:
    """Return this entry's device for the identifier.

    HA 2026.10 deprecated ``async_get_device`` (identifiers are no longer unique
    across config entries; it stops working in 2027.8). Its successor is scoped to
    the owning config entry. Older HA versions only have ``async_get_device``.
    """
    if hasattr(registry, "async_get_device_by_identifier"):
        return registry.async_get_device_by_identifier(identifier, entry_id)
    return registry.async_get_device(identifiers={identifier})


def _async_migrate_unique_id(
    hass: HomeAssistant, entry: ConfigEntry, device_id: str | None
) -> None:
    """Move the entry from a host:port unique_id to the device's stable id.

    Entity unique_ids and the device registry identifier are prefixed with the
    entry unique_id, so those must migrate along or every entity would be
    orphaned and recreated.
    """
    old = entry.unique_id or entry.entry_id
    if not device_id or entry.unique_id == device_id:
        return
    for other in hass.config_entries.async_entries(DOMAIN):
        if other.entry_id != entry.entry_id and other.unique_id == device_id:
            return  # would collide; leave the old unique_id in place

    ent_reg = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        if entity.unique_id.startswith(f"{old}_"):
            ent_reg.async_update_entity(
                entity.entity_id,
                new_unique_id=f"{device_id}_{entity.unique_id[len(old) + 1:]}",
            )

    dev_reg = dr.async_get(hass)
    if device := _async_get_own_device(dev_reg, (DOMAIN, old), entry.entry_id):
        dev_reg.async_update_device(device.id, new_identifiers={(DOMAIN, device_id)})

    hass.config_entries.async_update_entry(entry, unique_id=device_id)


def _async_apply_name_suffix(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Append the configured suffix to the entity names in the registry.

    Turns e.g. "Popup" into "Popup Veranda" so multiple PiPup devices stay
    distinguishable in target pickers. Only names we set ourselves (or unset
    names) are touched — manual renames by the user are left alone. Clearing
    the suffix removes our names again.
    """
    suffix = (entry.options.get(CONF_NAME_SUFFIX) or "").strip()
    applied = entry.options.get(CONF_NAME_SUFFIX_APPLIED) or ""

    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        base = entity.original_name
        # overlay entities carry the overlay's own name already
        if not base or entity.config_subentry_id:
            continue
        ours = f"{base} {applied}" if applied else None
        if suffix:
            new_name = f"{base} {suffix}"
            if (entity.name is None or entity.name == ours) and entity.name != new_name:
                registry.async_update_entity(entity.entity_id, name=new_name)
        elif ours and entity.name == ours:
            registry.async_update_entity(entity.entity_id, name=None)

    if applied != suffix:
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_NAME_SUFFIX_APPLIED: suffix}
        )


async def _async_update_listener(hass: HomeAssistant, entry: PiPupConfigEntry) -> None:
    """Apply an entry change; reload when it can't be applied in place.

    Reloads on a new address, an added or removed overlay, another update source
    or a changed polling interval. Other option changes (e.g. the default-position
    select) apply at call time and don't need a reload.
    """
    _async_apply_name_suffix(hass, entry)
    async_link_parent(hass, entry)

    coordinator = entry.runtime_data
    # a new address (zeroconf or the user step found the TV elsewhere): the client is
    # built for one host:port. The config flow used to reload the entry itself;
    # since HA 2026.12 it leaves that to an entry's update listener (#55).
    if (entry.data[CONF_HOST], entry.data[CONF_PORT]) != (
        coordinator.client.host,
        coordinator.client.port,
    ):
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return
    # an overlay added or removed: its entities are built at setup
    current = {sub.subentry_id for sub in overlay_subentries(entry)}
    if current != coordinator.overlays.subentry_ids:
        removed = [
            coordinator.overlays.popup_ids[sub_id]
            for sub_id in coordinator.overlays.subentry_ids - current
            if sub_id in coordinator.overlays.popup_ids
        ]
        hass.config_entries.async_schedule_reload(entry.entry_id)
        # a removed overlay's popup would otherwise stay on the TV
        await _async_cancel_overlay_popups(coordinator.client, removed, coordinator.data)
        return
    regrant = regrant_options(entry.options)
    if regrant != coordinator.applied_regrant:
        coordinator.applied_regrant = regrant
        coordinator.reset_regrant()
    pages = entry.options.get(CONF_OVERLAY_PAGES)
    if pages != coordinator.applied_pages:
        coordinator.applied_pages = pages
        coordinator.overlays.async_pages_changed()
    source = entry.options.get(CONF_UPDATE_SOURCE) or DEFAULT_UPDATE_SOURCE
    if coordinator.applied_update_source not in (None, source):
        # the update entity is built for one source (or dropped for "off")
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return
    coordinator.applied_update_source = source
    # No reload coming: config entities (default position, automatic updates) read the
    # options live, so redraw them now instead of at the next poll or push. Not earlier:
    # entities of a removed overlay would look up a subentry that is gone.
    coordinator.async_update_listeners()
    if coordinator.push_active:
        return  # push: the poll interval does not apply
    scan_interval = entry.options.get(CONF_SCAN_INTERVAL)
    desired = (
        timedelta(seconds=scan_interval) if scan_interval else DEFAULT_SCAN_INTERVAL
    )
    if coordinator.update_interval != desired:
        # Schedule rather than await: awaiting a reload from inside the entry's own
        # update listener races with setup-retry (and HA warns that awaiting it here
        # stops working in 2026.12).
        hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: PiPupConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        # 2.1.0b2 (PiPup #95): the key path's kept-open ADB connection
        await async_close_key_connection(hass, entry.data[CONF_HOST])
    return unloaded


async def _async_cancel_overlay_popups(
    client: PiPupClient, ids: list[str], state: dict | None
) -> None:
    """Best effort: take these overlay popups off the TV, if they are on it."""
    on_screen = set(popup_ids(state))
    for popup_id in ids:
        if popup_id not in on_screen:
            continue
        try:
            await client.cancel(popup_id)
        except PiPupError as err:
            _LOGGER.debug("PiPup: could not take overlay popup %s off the TV: %s", popup_id, err)


async def async_remove_entry(hass: HomeAssistant, entry: PiPupConfigEntry) -> None:
    """Clean up after a deleted entry: the TV's webhook, overlay popups, overlay store.

    Everything here is best effort; a TV that is off just keeps its state until the
    integration is set up again (the webhook then 404s and the app ignores it).
    """
    hass.data.get(DOMAIN, {}).get("other_app_seen", {}).pop(entry.entry_id, None)
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_OTHER_APP}_{entry.entry_id}")
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_REGRANT_STOPPED}_{entry.entry_id}")
    try:
        await overlay_store(hass, entry.entry_id).async_remove()
    except Exception:  # noqa: BLE001 - removal must never fail
        _LOGGER.debug("PiPup: could not remove the overlay store", exc_info=True)

    host, port = entry.data.get(CONF_HOST), entry.data.get(CONF_PORT)
    if not host or not port:
        return
    client = PiPupClient(async_get_clientsession(hass), host, port)
    try:
        state = await client.state()
    except PiPupError as err:
        _LOGGER.debug("PiPup at %s unreachable on removal: %s", host, err)
        return
    except Exception:  # noqa: BLE001
        _LOGGER.debug("PiPup: reading the state on removal failed", exc_info=True)
        return

    if entry.data.get(CONF_PUSH_WEBHOOK_ID):
        try:
            await client.settings(webhook="")
        except PiPupError as err:  # includes PiPupUnsupportedError
            _LOGGER.debug("PiPup at %s: could not clear the push webhook: %s", host, err)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("PiPup: clearing the push webhook failed", exc_info=True)

    try:
        await _async_cancel_overlay_popups(
            client,
            [
                sub.data[CONF_OVERLAY_POPUP_ID]
                for sub in overlay_subentries(entry)
                if sub.data.get(CONF_OVERLAY_POPUP_ID)
            ],
            state,
        )
    except Exception:  # noqa: BLE001
        _LOGGER.debug("PiPup: taking the overlays off the TV failed", exc_info=True)
