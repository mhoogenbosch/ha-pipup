"""Update entity: compare installed app version with the latest GitHub release."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

import aiohttp
from awesomeversion import AwesomeVersion, AwesomeVersionException

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .adb import (
    REASONS,
    AdbError,
    PiPupAdb,
    async_download_apk,
    auto_update_installs,
    effective_method,
    forget_apk,
    requires_remote,
    release_apk,
)
from .api import PiPupError
from .app_identity import is_variant
from .auto_update import parse_time, window_start
from .const import (
    AUTO_UPDATE_MAX_FAILURES,
    CONF_AUTO_UPDATE,
    CONF_QUIET_END,
    CONF_QUIET_START,
    CONF_BETA_UPDATES,
    CONF_UPDATE_SOURCE,
    DEFAULT_QUIET_END,
    DEFAULT_QUIET_START,
    DEFAULT_UPDATE_SOURCE,
    DOMAIN,
    INSTALL_METHOD_ADB,
    ISSUE_ADB_OWN_KEY,
    ISSUE_AUTO_UPDATE_FAILED,
    UPDATE_SOURCE_OFF,
)
from .coordinator import PiPupCoordinator
from .entity import PiPupEntity

_LOGGER = logging.getLogger(__name__)

# GitHub releases of the PiPup fork; polled sparingly (anonymous rate limit).
def _source_urls(source: str, beta: bool = False) -> tuple[str, str]:
    """(releases URL, release page) for an update source.

    ``github:<owner>/<repo>`` reads that repo's latest release, or with `beta` its
    newest releases including prereleases (1.32.0b3); an http(s) folder URL reads
    ``<folder>/releases.json`` (GitHub's releases list, e.g. a LAN mirror).
    """
    if source.startswith("github:"):
        repo = source[len("github:"):]
        return (
            f"https://api.github.com/repos/{repo}/releases"
            + ("?per_page=20" if beta else "/latest"),
            f"https://github.com/{repo}/releases",
        )
    folder = source.rstrip("/")
    return f"{folder}/releases.json", f"{folder}/"
# How often each entity re-reads the shared cache. Deliberately shorter than the
# cache TTL: a poll that finds a live cache entry costs nothing, so a short
# interval only means a refreshed tag reaches every TV quickly. Equal values
# would let an entity sit a full cycle behind a cache another entity refreshed.
SCAN_INTERVAL = timedelta(hours=1)
# One TV per config entry, but the latest release is the same for all of them —
# cache it process-wide so N TVs make one GitHub call per interval, not N.
_CACHE_KEY = "latest_release_cache"
_CACHE_TTL = timedelta(hours=6)
# A failed fetch (rate limit, no internet) is remembered too, briefly, so every
# entity's poll does not hit the source again right away.
_FAILURE_TTL = timedelta(minutes=15)
# one fetch per source at a time: N TVs starting together make one call, not N
_LOCK_KEY = "latest_release_locks"
# How long the entity keeps reporting progress after our own install request when the
# device has not confirmed the new version yet. Matches the app's abandoned-install
# deadline; on Android < 12 this window is where someone confirms on the TV.
INSTALL_PROGRESS_DEADLINE = timedelta(minutes=15)
# ADB install: the key is expected to be authorised already (the options flow did
# that), so no long wait for a prompt nobody is looking at
ADB_AUTH_TIMEOUT = 5.0
# after `pm install` the old process is gone; any answer on /state is the new app
ADB_APP_BACK_TIMEOUT = 30.0
ADB_APP_BACK_POLL = 2.0
# Automatic updates: how often each TV checks whether it is its turn. Short enough
# that a TV which comes online inside the window is still reached that night.
AUTO_TICK = timedelta(minutes=10)
# one TV at a time, across all entries: the lock covers an ADB install, the set the
# app's own updates that run on after the request (entity ids)
_AUTO_LOCK_KEY = "auto_update_lock"
_AUTO_RUNNING_KEY = "auto_update_running"
# failures the user has to fix on the TV (or in the options): a repair right away
_USER_FIXABLE = {
    "not_authorized",
    "signature_mismatch",
    "key_unreadable",
}


def _cache_key(source: str, beta: bool) -> str:
    """Releases only and releases-with-betas are cached apart: TVs differ."""
    return f"{source}#beta" if beta else source


def _release_version(release: dict) -> AwesomeVersion | None:
    try:
        return AwesomeVersion((release.get("tag_name") or "").lstrip("v"))
    except AwesomeVersionException:
        return None


def _pick_release(releases: list, beta: bool) -> dict:
    """The newest usable release from a releases list.

    Releases only: the first that is neither draft nor prerelease (the same pick as
    the app). With `beta`: prereleases count too, and the highest version wins, so a
    hotfix tagged after a beta does not hide the beta (0.32.0-beta.3 < 0.32.0).
    """
    usable = [
        r for r in releases
        if isinstance(r, dict) and not r.get("draft") and (beta or not r.get("prerelease"))
    ]
    if not usable:
        return {}
    if not beta:
        return usable[0]
    versioned = [(v, r) for r in usable if (v := _release_version(r)) is not None]
    if not versioned:
        return usable[0]
    best = versioned[0]
    for candidate in versioned[1:]:
        try:
            if candidate[0] > best[0]:
                best = candidate
        except AwesomeVersionException:
            continue
    return best[1]


async def _latest_release_tag(
    hass: HomeAssistant, source: str, force: bool = False, beta: bool = False
) -> str | None:
    """Return the latest release tag (without leading v) of a source, cached per TTL.

    `force` bypasses the cache — used when a device reports a version the cache
    does not know yet, which can only mean the cached value is out of date.
    `beta` (1.32.0b3) counts prereleases too.
    """
    key = _cache_key(source, beta)
    domain_data = hass.data.setdefault(DOMAIN, {})
    caches = domain_data.setdefault(_CACHE_KEY, {})
    lock = domain_data.setdefault(_LOCK_KEY, {}).setdefault(key, asyncio.Lock())
    async with lock:
        # checked under the lock: whoever held it may just have filled the cache
        cache = caches.get(key)
        now = dt_util.utcnow()
        if cache and not force and cache["expires"] > now:
            return cache["tag"]
        return await _fetch_release_tag(hass, source, caches, cache, now, beta)


async def _fetch_release_tag(
    hass: HomeAssistant,
    source: str,
    caches: dict,
    cache: dict | None,
    now,
    beta: bool = False,
) -> str | None:
    """Fetch the tag from the source and cache it; keep the known tag on failure."""
    key = _cache_key(source, beta)
    known = cache["tag"] if cache else None
    session = async_get_clientsession(hass)
    try:
        async with session.get(
            _source_urls(source, beta)[0], timeout=aiohttp.ClientTimeout(total=15)
        ) as resp:
            if resp.status != 200:
                _LOGGER.debug("GitHub releases returned %s", resp.status)
                caches[key] = {"tag": known, "expires": now + _FAILURE_TTL}
                return known
            data = await resp.json()
    except (aiohttp.ClientError, TimeoutError) as err:
        _LOGGER.debug("Could not fetch latest PiPup release: %s", err)
        caches[key] = {"tag": known, "expires": now + _FAILURE_TTL}
        return known

    if isinstance(data, list):
        # a folder's releases.json, or GitHub's list for betas
        data = _pick_release(data, beta)
    tag = (data.get("tag_name") or "").lstrip("v") or None
    # the whole release too: the ADB install needs its APK asset and digest
    caches[key] = {"tag": tag, "release": data, "expires": now + _CACHE_TTL}
    return tag


async def _latest_release(
    hass: HomeAssistant, source: str, beta: bool = False
) -> dict | None:
    """The cached release behind the latest tag, fetched when not cached."""
    key = _cache_key(source, beta)
    await _latest_release_tag(hass, source, beta=beta)
    cache = hass.data[DOMAIN][_CACHE_KEY].get(key) or {}
    if not cache.get("release"):
        await _latest_release_tag(hass, source, force=True, beta=beta)
        cache = hass.data[DOMAIN][_CACHE_KEY].get(key) or {}
    return cache.get("release")


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the update entity."""
    coordinator: PiPupCoordinator = entry.runtime_data
    source = entry.options.get(CONF_UPDATE_SOURCE) or DEFAULT_UPDATE_SOURCE
    if source == UPDATE_SOURCE_OFF:
        # off = no update checks at all, from HA or the TV: drop a leftover entity
        registry = er.async_get(hass)
        unique_id = f"{entry.unique_id or entry.entry_id}_app_update"
        if entity_id := registry.async_get_entity_id("update", DOMAIN, unique_id):
            registry.async_remove(entity_id)
        return
    async_add_entities(
        [PiPupUpdateEntity(coordinator, entry, source)], update_before_add=True
    )


class PiPupUpdateEntity(PiPupEntity, UpdateEntity):
    """Shows when a newer PiPup fork APK is available."""

    _attr_translation_key = "app_update"

    def __init__(self, coordinator: PiPupCoordinator, entry, source: str) -> None:
        """Initialize the update entity."""
        super().__init__(coordinator, entry, "app_update")
        self._source = source
        self._attr_release_url = _source_urls(source)[1]
        self._latest: str | None = None
        self._install_requested_at = None
        # the version the TV ran when Install was pressed: any other version = landed
        self._version_at_install: str | None = None
        # automatic updates: the last attempt (restored over restarts) and how many
        # nights in a row failed; `_auto_pending` = the app's own update requested by
        # an automatic run, waiting for the new version to show up
        self._last_auto: dict | None = None
        self._auto_failures = 0
        self._auto_pending = False
        # when the pending app-route run was requested (closes it even if the app
        # keeps reporting `installing`)
        self._auto_requested_at = None

    async def async_added_to_hass(self) -> None:
        """Restore the automatic-update record and start the nightly check."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            record = last.attributes.get("last_auto_update")
            if isinstance(record, dict):
                self._last_auto = dict(record)
            failures = last.attributes.get("auto_update_failures")
            if isinstance(failures, int):
                self._auto_failures = failures
            # restarted while the app's own update ran: pick that run up again, so
            # it still ends in a logbook entry (or a counted failure)
            if self._last_auto and self._last_auto.get("result") == "requested":
                requested = dt_util.parse_datetime(str(self._last_auto.get("time") or ""))
                if requested is not None:
                    self._auto_requested_at = dt_util.as_utc(requested)
                    self._install_requested_at = self._auto_requested_at
                    self._version_at_install = self._last_auto.get("from")
                    self._set_auto_pending(True)
        self.async_on_remove(
            async_track_time_interval(self.hass, self._async_auto_tick, AUTO_TICK)
        )
        self.async_on_remove(lambda: self._set_auto_pending(False))

    def _set_auto_pending(self, pending: bool) -> None:
        """Mark this TV's app-route run as running, for the one-TV-at-a-time rule."""
        self._auto_pending = pending
        running = self.hass.data.setdefault(DOMAIN, {}).setdefault(_AUTO_RUNNING_KEY, set())
        if pending:
            running.add(self.entity_id)
        else:
            running.discard(self.entity_id)
    @property
    def should_poll(self) -> bool:
        """Poll, unlike the other entities on this coordinator.

        This has to be a property. CoordinatorEntity declares should_poll as a
        cached_property returning False — correct for entities whose data comes
        from the coordinator, but this one also has to reach GitHub, which the
        coordinator knows nothing about. A class-level `_attr_should_poll = True`
        loses to that property and is silently ignored, which is exactly what
        happened up to 1.8.1: async_update ran once at setup and never again, so
        latest_version froze at whatever it was when Home Assistant started.
        """
        return True

    @property
    def _beta(self) -> bool:
        """Offer prereleases too (1.32.0b3): the option, and only with the ADB install.

        The app's own update only knows releases, so on a TV that updates itself a beta
        shown here could not be installed. Read live: no reload after the option.
        """
        options = self.coordinator.config_entry.options
        return bool(options.get(CONF_BETA_UPDATES)) and (
            effective_method(options, self.coordinator.data or {}) == INSTALL_METHOD_ADB
        )

    @property
    def installed_version(self) -> str | None:
        """Version reported by the app on the TV."""
        return self.coordinator.data.get("version")

    @property
    def latest_version(self) -> str | None:
        """Latest release tag on GitHub (without leading v).

        Nothing newer for another PiPup app: ours has a different signature, so Android
        would refuse to install it over that one (2.3.0b1).
        """
        if is_variant(self.coordinator.data):
            return self.installed_version
        return self._latest

    @property
    def supported_features(self) -> UpdateEntityFeature:
        """Offer Install only when the app can update itself (>= 0.6.0).

        PROGRESS has to come with it: Home Assistant only reads `in_progress` from
        an entity that declares PROGRESS. Without it, it shows its own flag, which
        is only set while `async_install` runs - and that returns as soon as the TV
        has accepted the request. Up to 1.19.0 the Install button therefore came
        back after a few seconds while the TV was still downloading, and a second
        press failed with "an update is already running".
        """
        if "update" in self.coordinator.data:
            return UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS
        return UpdateEntityFeature(0)

    @property
    def in_progress(self) -> bool:
        """True while the TV is downloading/installing the update.

        The app's own `installing` flag alone misses the window in practice: on
        Android 12+ the whole install takes a few seconds and the coordinator polls
        every 15, so pressing Install showed no progress at all and the version just
        jumped later. After our own install request the entity therefore reports
        progress until the installed version actually changes (or a deadline passes -
        matching the app's 15-minute abandoned-install deadline).
        """
        if bool((self.coordinator.data.get("update") or {}).get("installing")):
            return True
        if self._install_requested_at is None:
            return False
        if dt_util.utcnow() - self._install_requested_at > INSTALL_PROGRESS_DEADLINE:
            self._install_requested_at = None
            return False
        installed = self.installed_version
        if installed and (
            (self._latest and installed == self._latest)
            # also without a known latest tag (source unreachable, rate limited):
            # the TV now runs another version than when Install was pressed
            or installed != self._version_at_install
        ):
            self._install_requested_at = None  # it landed
            return False
        return True

    @property
    def update_percentage(self) -> int | None:
        """Download progress reported by the app (>= 0.23.0) while it downloads.

        None in every other phase (installing, waiting for the remote press) and on
        older apps: Home Assistant then shows an indeterminate progress indicator.
        """
        if not self.coordinator.online:
            # The app restarts itself to finish the install. The coordinator then
            # returns its previous data instead of failing (so last_update_success
            # stays true - 1.20.0 checked that and never caught this), which would
            # freeze the bar at the last percentage it saw.
            return None
        progress = (self.coordinator.data.get("update") or {}).get("progress")
        if isinstance(progress, int) and not isinstance(progress, bool):
            return max(0, min(100, progress))
        return None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Poll fast while an update runs, so the percentage moves; normal otherwise.

        Also closes an automatic run of the app's own update: it is a success once
        the version changed, a failure when the progress window ran out without.
        """
        in_progress = self.in_progress
        overdue = (
            self._auto_requested_at is not None
            and dt_util.utcnow() - self._auto_requested_at > INSTALL_PROGRESS_DEADLINE
        )
        if self._auto_pending and (not in_progress or overdue):
            # overdue: the app may keep reporting `installing`; the run ends anyway
            self._set_auto_pending(False)
            self._auto_requested_at = None
            before = self._version_at_install
            if self.installed_version != before:
                self._auto_result("success", before, "app")
            else:
                error = (self.coordinator.data.get("update") or {}).get("error")
                self._auto_result("app_update_not_landed", before, "app", error or "")
        elif self._auto_failures and self._up_to_date():
            # updated another way (Install pressed, the app's own check): the
            # failed nights no longer matter
            self._clear_auto_failures()
        self.coordinator.set_update_polling(in_progress)
        super()._handle_coordinator_update()

    @property
    def extra_state_attributes(self) -> dict[str, str | bool | None]:
        """Expose why an install did not land.

        Field report: "the update failed" with nothing anywhere in HA saying why,
        while the app had the reason in /state all along. Three causes, all visible
        here: a missing install permission (an `adb install -r` resets it); Android
        < 12, where the system shows a confirmation dialog ON THE TV that someone has
        to accept with the remote (`requires_remote`); and `pending_confirmation`,
        which is true while an install is actually waiting for that press right now —
        the app wakes the TV and shows a popup with an Install button (app >= 0.12.1).
        """
        update = self.coordinator.data.get("update") or {}
        permissions = self.coordinator.data.get("permissions") or {}
        requires_remote = self._requires_remote()
        method = effective_method(
            self.coordinator.config_entry.options, self.coordinator.data
        )
        if method == INSTALL_METHOD_ADB:
            requires_remote = False  # a shell install never asks
        return {
            "auto_update": self._auto_options()[0],
            "last_auto_update": self._last_auto,
            "auto_update_failures": self._auto_failures,
            "install_method": method,
            "install_error": update.get("error"),
            "install_permission": permissions.get("installPackages"),
            "requires_remote": requires_remote,
            "pending_confirmation": bool(update.get("pendingUserAction")),
        }

    def _requires_remote(self) -> bool:
        return requires_remote(self.coordinator.data)

    def _up_to_date(self) -> bool:
        installed = self.installed_version
        return bool(installed) and installed == self.latest_version

    @callback
    def _clear_auto_failures(self) -> None:
        self._auto_failures = 0
        ir.async_delete_issue(
            self.hass,
            DOMAIN,
            f"{ISSUE_AUTO_UPDATE_FAILED}_{self.coordinator.config_entry.entry_id}",
        )
        self.async_write_ha_state()

    async def async_install(self, version: str | None, backup: bool, **kwargs) -> None:
        """Trigger the app's self-update on the TV.

        On Android 12+ this completes silently; older devices show the system's
        install confirmation on screen, which has to be accepted with the remote.
        """
        if is_variant(self.coordinator.data):
            raise HomeAssistantError(
                "This TV runs another PiPup app, which PiPup cannot update; see Repairs"
            )
        if self.in_progress:
            # Normally unreachable from the UI (the button is disabled while
            # in_progress), but an action or automation can still call it.
            raise HomeAssistantError(
                "An update of the PiPup app is already running on this TV"
            )
        if (
            effective_method(self.coordinator.config_entry.options, self.coordinator.data)
            == INSTALL_METHOD_ADB
        ):
            try:
                await self._async_install_adb()
            except AdbError as err:
                raise HomeAssistantError(f"ADB install failed: {err}") from err
            # one TV per press: nothing else needs the ~8 MB any more
            forget_apk(self.hass)
            return
        try:
            await self._async_install_app()
        except PiPupError as err:
            raise HomeAssistantError(str(err)) from err

    async def _async_install_app(self) -> None:
        """Ask the app to update itself; progress runs until the version changes."""
        version_at_install = self.installed_version
        await self.coordinator.client.update_app()
        self._version_at_install = version_at_install
        self._install_requested_at = dt_util.utcnow()
        self.coordinator.set_update_polling(True)
        self.async_write_ha_state()
        await self.coordinator.async_refresh_soon()

    async def _async_install_adb(self, auto: bool = False) -> None:
        """Install the latest APK over ADB, like install.sh: no press on the TV.

        Runs inside async_install, so Home Assistant shows progress for its whole
        duration; in_progress stays true afterwards until the coordinator sees the
        new version, the same as for the app's own update. Raises AdbError.

        `auto`: an unattended run never opens the app on a TV that is on - someone
        may be watching. The install itself has landed then; the app starts the
        next time the TV is switched on (`tv_in_use`).
        """
        host = self.coordinator.client.host
        before = self.installed_version
        self._version_at_install = before
        self._install_requested_at = dt_util.utcnow()
        self.coordinator.set_update_polling(True)
        self.async_write_ha_state()
        try:
            self.coordinator.adb_installing = True  # no grant self-heal beside it
            release = await _latest_release(self.hass, self._source, beta=self._beta)
            if not release:
                raise AdbError("release_unavailable")
            apk = release_apk(release)
            if apk is None:
                raise AdbError("no_apk")
            data = await async_download_apk(self.hass, apk)
            async with PiPupAdb(
                self.hass, host, self.coordinator.config_entry.options
            ) as adb:
                await adb.connect(ADB_AUTH_TIMEOUT)
                await adb.install(data)
                await adb.start_service()
                if not await self._app_back():
                    # TCL's vendor guard freezes a background-started service
                    if auto and not await adb.asleep():
                        raise AdbError("tv_in_use")
                    _LOGGER.debug("PiPup on %s silent after install; opening it", host)
                    await adb.start_activity()
                    if not await self._app_back():
                        raise AdbError("app_not_back")
        except AdbError as err:
            self._install_requested_at = None
            self.async_write_ha_state()
            _LOGGER.warning("ADB install of PiPup on %s failed: %s", host, err)
            raise
        except BaseException:
            # anything unforeseen: no Install button stuck "in progress" for 15 min
            self._install_requested_at = None
            self.async_write_ha_state()
            raise
        finally:
            self.coordinator.adb_installing = False
        await self.coordinator.async_refresh()
        _LOGGER.info(
            "PiPup app on %s updated %s → %s (ADB)",
            self.coordinator.config_entry.title,
            before,
            self.installed_version,
        )

    def _auto_options(self):
        """(enabled, window start, window end) from the options, read live."""
        options = self.coordinator.config_entry.options
        return (
            bool(options.get(CONF_AUTO_UPDATE, False)),
            parse_time(options.get(CONF_QUIET_START), DEFAULT_QUIET_START),
            parse_time(options.get(CONF_QUIET_END), DEFAULT_QUIET_END),
        )

    async def _async_auto_tick(self, _now=None) -> None:
        """Install a new release by itself: inside the window, once a night, one TV
        at a time, only when nothing is on screen.

        Nothing here waits on another TV: a TV whose turn it is while another one
        installs simply tries again at the next tick.
        """
        enabled, start, end = self._auto_options()
        if not enabled:
            if self._auto_failures:
                self._clear_auto_failures()  # switched off: no repair about it
            return
        night = window_start(dt_util.now(), start, end)
        if night is None:
            # the night's installs are over: the shared APK (~8 MB) can go
            forget_apk(self.hass)
            return
        if self._last_auto and self._attempted_since(night):
            return  # this night's attempt was made (success or not)
        if self.state != STATE_ON or self.in_progress or self._auto_pending:
            return  # nothing to install (also: a skipped version), or already busy
        record = self._last_auto or {}
        if record.get("waiting_for_tv") and record.get("to") == self.latest_version:
            return  # installed, the app waits for the TV to be switched on (tv_in_use)
        data = self.coordinator.data
        if not self.coordinator.online or data.get("visible"):
            return  # unreachable, or a popup on screen: try again at the next tick
        options = self.coordinator.config_entry.options
        method = effective_method(options, data)
        if not auto_update_installs(options, data):
            # the app's own update would wait for a press on the remote at night
            _LOGGER.debug("PiPup on %s: automatic update needs ADB here", self.entity_id)
            return
        lock = self.hass.data.setdefault(DOMAIN, {}).setdefault(
            _AUTO_LOCK_KEY, asyncio.Lock()
        )
        if lock.locked() or self.hass.data[DOMAIN].get(_AUTO_RUNNING_KEY):
            return  # another TV installs right now
        async with lock:
            before = self.installed_version
            try:
                if method == INSTALL_METHOD_ADB:
                    await self._async_install_adb(auto=True)
                else:
                    await self._async_install_app()
                    # closed in _handle_coordinator_update
                    self._auto_requested_at = dt_util.utcnow()
                    self._set_auto_pending(True)
                    self._last_auto = {"time": dt_util.now().isoformat(), "result": "requested",
                                       "from": before, "to": None, "method": "app"}
                    self.async_write_ha_state()
                    return
            except AdbError as err:
                if err.reason == "tv_in_use":
                    # installed; the app comes back when the TV is switched on
                    self._auto_result(
                        "success", before, "adb", REASONS["tv_in_use"], self.latest_version
                    )
                    # remembered (and restored): no reinstall while the app waits
                    self._last_auto["waiting_for_tv"] = True
                    self.async_write_ha_state()
                else:
                    self._auto_result(err.reason, before, "adb", err.detail)
                return
            except PiPupError as err:
                self._auto_result("app_unreachable", before, "app", str(err))
                return
            except Exception as err:  # noqa: BLE001 - a timer job: record, never retry every tick
                _LOGGER.exception("Automatic PiPup update on %s failed", self.entity_id)
                self._auto_result("unexpected", before, method, repr(err))
                return
        self._auto_result("success", before, "adb")

    def _attempted_since(self, night) -> bool:
        """Whether the last automatic attempt falls in the window that started at `night`."""
        when = dt_util.parse_datetime(str((self._last_auto or {}).get("time") or ""))
        if when is None:
            return False
        # On the wall clock: in the hour that repeats when the clocks go back, two
        # instants share one local time, and a UTC comparison would see a new night.
        local = when.astimezone(night.tzinfo).replace(tzinfo=None)
        return local >= night.replace(tzinfo=None)

    @callback
    def _auto_result(
        self, result: str, before, method: str, detail: str = "", after=None
    ) -> None:
        """Record an automatic run: logbook + log, failures counted, repair if needed."""
        name = self.coordinator.config_entry.title
        after = after or self.installed_version
        self._last_auto = {
            "time": dt_util.now().isoformat(),
            "result": result,
            "from": before,
            "to": after if result == "success" else None,
            "method": method,
        }
        issue_id = f"{ISSUE_AUTO_UPDATE_FAILED}_{self.coordinator.config_entry.entry_id}"
        if result == "success":
            self._auto_failures = 0
            message = f"PiPup app updated {before} → {after} ({method.upper()})"
            if detail:
                message += f"; {detail}"
            _LOGGER.info("%s: %s", name, message)
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        else:
            self._auto_failures += 1
            reason = REASONS.get(result, result)
            message = f"automatic PiPup app update failed: {reason}"
            if detail:
                message += f" ({detail})"
            _LOGGER.warning("%s: %s; next try tomorrow night", name, message)
            entry_id = self.coordinator.config_entry.entry_id
            own_key_pending = (
                result == "not_authorized"
                and ir.async_get(self.hass).async_get_issue(
                    DOMAIN, f"{ISSUE_ADB_OWN_KEY}_{entry_id}"
                ) is not None
            )
            # 2.2.0: a TV that has not allowed PiPup's own key yet already has a repair
            # that says what to do; a second one about the same refusal only confuses
            if own_key_pending:
                pass
            elif result in _USER_FIXABLE or self._auto_failures >= AUTO_UPDATE_MAX_FAILURES:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    issue_id,
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key=ISSUE_AUTO_UPDATE_FAILED,
                    translation_placeholders={
                        "name": name,
                        "reason": reason,
                        "failures": str(self._auto_failures),
                    },
                )
        if "logbook" in self.hass.config.components:
            from homeassistant.components.logbook import async_log_entry

            async_log_entry(self.hass, name, message, DOMAIN, self.entity_id)
        self.async_write_ha_state()

    async def _app_back(self) -> bool:
        """Wait for /state to answer again after the install."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + ADB_APP_BACK_TIMEOUT
        while True:
            try:
                await self.coordinator.client.state()
            except PiPupError:
                if loop.time() >= deadline:
                    return False
                await asyncio.sleep(ADB_APP_BACK_POLL)
            else:
                return True

    async def async_update(self) -> None:
        """Refresh the latest release tag from the shared cache.

        A TV running a version the cache does not know about means the cache is
        stale (a release tagged inside the 6h TTL, or the app self-updated
        first) — refetch immediately so "latest" never lags behind "installed".
        """
        self._latest = await _latest_release_tag(self.hass, self._source, beta=self._beta)
        installed = self.installed_version
        if installed and self._latest and installed != self._latest:
            try:
                newer = AwesomeVersion(installed) > AwesomeVersion(self._latest)
            except AwesomeVersionException:
                # an unparseable version on either side: nothing to compare, keep the tag
                newer = False
            if newer:
                self._latest = await _latest_release_tag(
                    self.hass, self._source, force=True, beta=self._beta
                )
