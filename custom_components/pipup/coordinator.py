"""Data coordinator for the PiPup integration."""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from homeassistant.components import webhook as webhook_component
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .adb import (
    ADB_MEDIA_KEYS,
    ADB_NAMED_KEYS,
    AdbError,
    KEYCODE_SLEEP,
    KEYCODE_WAKEUP,
    PiPupAdb,
    adb_ready,
    async_adb_close_dialogs,
    async_adb_screensaver,
    async_adb_key,
    auto_update_installs,
    valid_adb_keycode,
)
from .api import PiPupClient, PiPupError, PiPupUnsupportedError
from .app_identity import OTHER_APP, OTHER_APP_VARIANT, is_variant
from .const import (
    CONF_ADB_PORT,
    CONF_ADB_REGRANT,
    POWER_STATE_OFF,
    POWER_STATE_ON,
    CONF_PUSH_WEBHOOK_ID,
    CONF_SLEEP_OVER_ADB,
    KEY_ALIASES,
    CONF_SCAN_INTERVAL,
    CONF_UPDATE_SOURCE,
    DEFAULT_UPDATE_SOURCE,
    UPDATE_SOURCE_OFF,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_PUSH,
    ISSUE_NO_OVERLAY,
    ISSUE_NO_OVERLAY_FIXABLE,
    ISSUE_OTHER_APP,
    ISSUE_REGRANT_STOPPED,
    OTHER_APP_CONFIRMATIONS,
    PUSH_HEARTBEAT_INTERVAL,
    UPDATE_POLL_INTERVAL,
)
from .services import async_revoke_button_tokens

_LOGGER = logging.getLogger(__name__)

# 2.1.0b2 (PiPup #95): after KEYCODE_WAKEUP over ADB, how long the screen gets before
# the app is asked whether it is on, and the key is sent once more if it is not
ADB_WAKE_RETRY_DELAY = 2.0

# The app answers /notify and /cancel before the popup view is actually created or
# torn down: measured on a Nokia 8010, /state read ~20 ms after the reply still had no
# popup, ~75 ms later it did. Refreshing inside that window shows the old state until
# the next poll, so the post-call refresh waits this long first.
POST_CALL_SETTLE_SECONDS = 0.5
# Grant self-heal: one ADB attempt at a time per TV, at most one per this many seconds,
# so a grant the TV refuses does not turn into an ADB connection on every push
REGRANT_MIN_INTERVAL = 600
# still or again missing within this many seconds after a heal, this many heals in a row:
# something on the TV takes the grants away or refuses them, so stop. Not a count per day: a
# TCL loses them at every switch to a kids profile (PiPup #126), and a heal is right there
REGRANT_LOST_AGAIN_SECONDS = 3600
REGRANT_MAX_HEALS = 3
# the regrant connects to a TV that already trusts HA: never wait for a prompt long
REGRANT_AUTH_TIMEOUT = 5.0
# the grants the app reports that ADB can set; None = the device has no such grant
REGRANT_KEYS = ("overlay", "installPackages", "autoStart")


def watch_keys(data: Mapping[str, Any] | None) -> list[str] | None:
    """The TV values the app follows (PiPup #119); None when it cannot."""
    watch = (data or {}).get("watch")
    return list(watch.get("keys") or []) if isinstance(watch, dict) else None


def regrant_options(options: Mapping[str, Any]) -> tuple[Any, ...]:
    """The options a heal depends on: a change starts it over."""
    return options.get(CONF_ADB_REGRANT), options.get(CONF_ADB_PORT)


def missing_grants(
    permissions: Any, accessibility_was_on: bool, heal_unfinished: bool = False
) -> list[str]:
    """Grants the app reports missing that a regrant can set back.

    Accessibility counts only when it was on before: it is opt-in, and a TV whose user
    never enabled it must not get it from a heal. And only together with another grant:
    lost alone, someone switched it off on the TV, where a reinstall resets them all.
    `heal_unfinished`: a heal that had to set it did not get that far, so alone counts.
    """
    if not isinstance(permissions, dict):
        return []
    missing = [key for key in REGRANT_KEYS if permissions.get(key) is False]
    if permissions.get("accessibility") is False and accessibility_was_on:
        if missing or heal_unfinished:
            missing.append("accessibility")
    return missing


def popups_on_screen(data: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Every popup on the TV, in stack order (last = on top).

    App >= 0.24.0 reports the list itself; an older app shows one
    popup at a time, reported as `popup` while `visible`.
    """
    data = data or {}
    if isinstance(data.get("popups"), list):
        return [p for p in data["popups"] if isinstance(p, dict)]
    if data.get("visible") and isinstance(data.get("popup"), dict):
        return [data["popup"]]
    return []


def popup_ids(data: dict[str, Any] | None) -> list[str | None]:
    """Ids of the popups on the TV, in stack order; None for a popup without an id."""
    return [p.get("id") for p in popups_on_screen(data)]


class PiPupCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls /state of a single PiPup device.

    FireTV sticks cut their network entirely in standby, so after the first
    successful refresh a failed poll only flips ``online`` to False and keeps
    the last data — entities stay available instead of flapping to
    unavailable; the connectivity sensor reflects reachability.
    """

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize coordinator."""
        self.client = PiPupClient(
            async_get_clientsession(hass),
            entry.data[CONF_HOST],
            entry.data[CONF_PORT],
        )
        self.online = False
        # set once the push webhook is registered (app >= 0.24.0); polling stops then
        self._webhook_id: str | None = None
        self._asserting = False
        # last webhook warning logged; the heartbeat repeats it at debug level
        self._webhook_warning: str | None = None
        self._setting_up_push = False
        # update source the entities were built with; a change reloads the entry
        self.applied_update_source: str | None = None
        # the watched TV values the sensors were built with; another list reloads the entry
        self.applied_watch: list[str] | None = None  # None until setup is done
        # event/reason/removedId/replacedId of the last push, read by the overlays
        # to say why their popup left the screen
        self.last_event: dict[str, Any] = {}
        # the entry's OverlayManager, set in async_setup_entry
        self.overlays: Any = None
        self.applied_pages: str | None = None

        scan_interval = entry.options.get(CONF_SCAN_INTERVAL)
        update_interval = (
            timedelta(seconds=scan_interval)
            if scan_interval
            else DEFAULT_SCAN_INTERVAL
        )

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.data[CONF_HOST]}",
            update_interval=update_interval,
            config_entry=entry,
        )
        self._normal_interval = update_interval
        self._sw_version: str | None = None
        # grant self-heal: whether the app's accessibility service was seen on, and the last heal
        self._accessibility_was_on = False
        self._accessibility_unfinished = False
        self._regranting = False
        # set by the update entity: an install over ADB sets the grants itself, and the
        # app does not know about it (/state.update is only its own update)
        self.adb_installing = False
        self._regrant_at = 0.0
        # the TV does not trust HA: another try would put a prompt on it each time
        self._regrant_refused = False
        # heals that worked, each within REGRANT_LOST_AGAIN_SECONDS of the one before
        self._regrant_healed_at: float | None = None
        self._regrant_heals = 0
        self._regrant_stopped = False
        self.last_regrant: dict[str, Any] | None = None
        self.applied_regrant = regrant_options(self.config_entry.options)

    def set_update_polling(self, active: bool) -> None:
        """Poll every UPDATE_POLL_INTERVAL while an app update runs, normally otherwise.

        Called by the update entity on every state change; a no-op when the interval
        already matches. The new interval applies from the next scheduled refresh.
        """
        target = UPDATE_POLL_INTERVAL if active else self._normal_interval
        if self.update_interval != target:
            self.update_interval = target

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch /state from the device."""
        try:
            data = await self.client.state()
        except PiPupError as err:
            if isinstance(err, PiPupUnsupportedError):
                self._note_other_app(OTHER_APP)
            self.online = False
            if self.data is None:
                # first refresh: fail so setup retries until the TV answers
                # (conditional entities and the id migration need real data)
                raise UpdateFailed(str(err)) from err
            _LOGGER.debug("PiPup at %s unreachable: %s", self.client.host, err)
            return self.data
        self.online = True
        self._note_other_app(OTHER_APP_VARIANT if is_variant(data) else None)
        self._check_watch(data)
        # Every next request tells the app whether Home Assistant installs its updates
        # (app >= 0.30.1 then skips its own Install popup, PiPup #76). Read live, so an
        # options change counts from the next poll without a reload.
        self.client.auto_update = not is_variant(data) and auto_update_installs(
            self.config_entry.options, data
        )
        self._check_overlay_permission(data)
        self._check_grants(data)
        self._sync_sw_version(data)
        push = data.get("push") or {}
        # The app lost its webhook (reinstall wipes its prefs): set it again.
        if self._webhook_id and not push.get("webhook"):
            self.hass.async_create_task(self.async_assert_webhook())
        # The app gained push after setup (self-update from an app < 0.24.0): set it
        # up now instead of polling until the next reload. HA starts the task eagerly,
        # before this data is stored, so the support is passed in explicitly.
        elif self._webhook_id is None and push.get("supported") and not self._setting_up_push:
            self._setting_up_push = True
            self.hass.async_create_task(self._async_setup_push_later())
        return data

    async def _async_setup_push_later(self) -> None:
        """Set up push for an app that gained it after setup."""
        try:
            await self.async_setup_push(supported=True)
        finally:
            self._setting_up_push = False

    def _sync_sw_version(self, data: dict[str, Any]) -> None:
        """Keep the device's sw_version equal to the app version on the TV.

        DeviceInfo only sets it when the entities are created, so after a
        self-update the device page showed the old version until the next reload.
        Only touches the registry when the version actually changed.
        """
        version = data.get("version")
        if not version or version == self._sw_version:
            return
        from . import _async_get_own_device  # local: __init__ imports this module

        registry = dr.async_get(self.hass)
        entry = self.config_entry
        device = _async_get_own_device(
            registry, (DOMAIN, entry.unique_id or entry.entry_id), entry.entry_id
        )
        if device is None:
            return  # entities not set up yet; DeviceInfo carries the version then
        if device.sw_version != version:
            registry.async_update_device(device.id, sw_version=version)
        self._sw_version = version

    @property
    def push_supported(self) -> bool:
        """True when the app can push its state (app >= 0.24.0)."""
        return bool(((self.data or {}).get("push") or {}).get("supported"))

    @property
    def push_active(self) -> bool:
        """True when this entry receives pushes and does not poll."""
        return self._webhook_id is not None

    async def async_setup_push(self, supported: bool | None = None) -> None:
        """Register this entry's push webhook and hand its URL to the app.

        From then on the coordinator does not poll: the app POSTs its /state JSON on
        every change, and /state is read only at setup, after this integration's own
        calls, and on Sync. An app without push keeps the timed poll.
        """
        if self._webhook_id is not None or not (supported or self.push_supported):
            return
        entry = self.config_entry
        webhook_id = entry.data.get(CONF_PUSH_WEBHOOK_ID)
        if not webhook_id:
            webhook_id = secrets.token_hex(16)
            self.hass.config_entries.async_update_entry(
                entry, data={**entry.data, CONF_PUSH_WEBHOOK_ID: webhook_id}
            )
        try:
            webhook_component.async_register(
                self.hass,
                DOMAIN,
                f"PiPup push ({entry.title})",
                webhook_id,
                self._async_handle_push,
                local_only=True,
                allowed_methods=["POST"],
            )
        except ValueError:
            _LOGGER.debug("Push webhook for %s already registered", entry.title)
        self._webhook_id = webhook_id
        # Pushes make every change immediate; a slow heartbeat poll stays so a TV that
        # sleeps or drops off the network still turns unavailable (a push never says so).
        self._normal_interval = max(self._normal_interval, PUSH_HEARTBEAT_INTERVAL)
        if self.update_interval != UPDATE_POLL_INTERVAL:
            self.update_interval = self._normal_interval
        await self.async_assert_webhook()

    @callback
    def async_teardown_push(self) -> None:
        """Unregister the push webhook (entry unload)."""
        if self._webhook_id is not None:
            webhook_component.async_unregister(self.hass, self._webhook_id)
            self._webhook_id = None

    async def async_assert_webhook(self) -> None:
        """Send the webhook URL to the app (it answers with a "settings" push)."""
        if self._webhook_id is None or self._asserting:
            return
        self._asserting = True
        try:
            base = get_url(self.hass, allow_external=False, prefer_external=False)
            await self.client.settings(webhook=f"{base}/api/webhook/{self._webhook_id}")
        except NoURLAvailableError:
            self._warn_webhook(
                f"PiPup push for {self.config_entry.title}: HA has no internal URL the "
                "TV can reach; set one under Settings > System > Network"
            )
        except PiPupError as err:
            self._warn_webhook(
                f"PiPup push for {self.config_entry.title}: cannot set webhook: {err}"
            )
        else:
            self._webhook_warning = None
        finally:
            self._asserting = False

    def _warn_webhook(self, message: str) -> None:
        """Log a webhook problem once; the heartbeat's repeats go to debug."""
        if message == self._webhook_warning:
            _LOGGER.debug("%s", message)
            return
        self._webhook_warning = message
        _LOGGER.warning("%s", message)

    async def async_apply_app_settings(self) -> None:
        """Send the update source option to the app (app >= 0.24.0), so the TV's own
        release check uses the same source as the update entity, or none at all."""
        if not self.push_supported:
            return  # older app: no updateSource setting
        source = self.config_entry.options.get(CONF_UPDATE_SOURCE) or DEFAULT_UPDATE_SOURCE
        values = (
            {"updateChecks": "false"}
            if source == UPDATE_SOURCE_OFF
            else {"updateChecks": "true", "updateSource": source}
        )
        try:
            await self.client.settings(**values)
        except PiPupError as err:
            _LOGGER.warning("PiPup %s: cannot set update source: %s",
                            self.config_entry.title, err)

    async def async_sync(self) -> None:
        """Read /state now and re-assert the webhook (Sync button, pipup.sync)."""
        await self.async_refresh()
        if self._webhook_id is None:
            await self.async_setup_push()
        else:
            await self.async_assert_webhook()
        await self.async_apply_app_settings()

    async def _async_handle_push(self, hass: HomeAssistant, webhook_id: str, request) -> None:
        """Take one pushed state from the app."""
        try:
            data = await request.json()
        except ValueError:
            _LOGGER.warning("PiPup push: invalid JSON on %s", self.config_entry.title)
            return
        if not isinstance(data, dict) or data.get("app") != "PiPup":
            return
        extra = {
            k: data.pop(k, None)
            for k in (
                "event", "reason", "shownId", "removedId", "replacedId",
                "key", "old", "new",  # watch (PiPup #119)
            )
        }
        self.online = True
        self._check_watch(data)
        self._check_overlay_permission(data)
        self._check_grants(data)
        self._sync_sw_version(data)
        self.last_event = extra
        self.async_set_updated_data(data)
        if extra["event"] == "popup_removed":
            # 2.2.0 (PiPup #106): a keep-open popup's button token ends with the popup
            async_revoke_button_tokens(
                hass, extra["removedId"], data.get("id") or self.config_entry.unique_id
            )
        from . import _async_get_own_device  # local: __init__ imports this module

        entry = self.config_entry
        device = _async_get_own_device(
            dr.async_get(hass), (DOMAIN, entry.unique_id or entry.entry_id), entry.entry_id
        )
        hass.bus.async_fire(
            EVENT_PUSH,
            {
                "event": extra["event"],
                "reason": extra["reason"],
                "popup_id": (data.get("popup") or {}).get("id"),
                "shown_id": extra["shownId"],
                "popup_ids": popup_ids(data),
                "removed_id": extra["removedId"],
                "replaced_id": extra["replacedId"],
                "device_id": device.id if device else None,
                "pipup_id": data.get("id"),
                "device_name": data.get("name"),
                **(
                    {k: extra[k] for k in ("key", "old", "new")}
                    if extra["event"] == "watch"
                    else {}
                ),
            },
        )

    def _check_watch(self, data: dict[str, Any]) -> None:
        """Another list of watched TV values, from the options or set by hand: rebuild the sensors."""
        keys = watch_keys(data)
        if self.applied_watch is None or keys is None or keys == self.applied_watch:
            return
        self.applied_watch = keys
        self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)

    def _note_other_app(self, kind: str | None) -> None:
        """Raise a repair when another PiPup app answers, clear it when ours does (2.3.0b1).

        Only called with an answer from the TV: a TV that is off says nothing about its
        app, so it neither raises nor clears. The count is kept per entry outside this
        object, because a failed setup retries with a new coordinator every time.
        """
        entry = self.config_entry
        counts = self.hass.data.setdefault(DOMAIN, {}).setdefault("other_app_seen", {})
        issue_id = f"{ISSUE_OTHER_APP}_{entry.entry_id}"
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, issue_id)
        if kind is None:
            counts.pop(entry.entry_id, None)
            if issue is not None:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        seen, times = counts.get(entry.entry_id, (None, 0))
        times = times + 1 if seen == kind else 1
        counts[entry.entry_id] = (kind, times)
        if times < OTHER_APP_CONFIRMATIONS or (
            issue is not None and issue.translation_key == kind
        ):
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=kind,
            translation_placeholders={"name": entry.title, "host": self.client.host},
            learn_more_url="https://github.com/mhoogenbosch/ha-pipup#another-pipup-app-on-the-tv",
        )

    def _check_overlay_permission(self, data: dict[str, Any]) -> None:
        """Raise/clear a repair issue for a missing overlay app-op (app >= 0.7.0).

        Without SYSTEM_ALERT_WINDOW the TV answers every popup with HTTP 200 and
        shows nothing, so nothing else in HA would ever reveal this. The app-op also
        resets on every reinstall, hence a repair rather than a one-off log line.
        Only touched on a change: the registry is not a polling target.
        """
        permissions = data.get("permissions")
        if not isinstance(permissions, dict):
            return  # older app: it cannot tell us
        overlay = permissions.get("overlay")
        if overlay is None:
            return

        issue_id = f"{ISSUE_NO_OVERLAY}_{self.config_entry.entry_id}"
        # Ask the registry rather than remembering the last value: the repair flow
        # closes the issue while the permission is still missing (someone has to
        # confirm it on the TV), and this is what raises it again if they did not.
        exists = ir.async_get(self.hass).async_get_issue(DOMAIN, issue_id) is not None

        if overlay:
            if exists:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        if exists:
            return
        # fixable when the app can open the screen itself (app >= 0.8.0); otherwise only
        # adb can do it, and then the issue carries the command as its description
        fixable = bool((permissions.get("fixable") or {}).get("overlay"))
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=fixable,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_NO_OVERLAY_FIXABLE if fixable else ISSUE_NO_OVERLAY,
            translation_placeholders={
                "name": self.config_entry.title,
                "host": self.client.host,
            },
            data={"entry_id": self.config_entry.entry_id},
            learn_more_url="https://github.com/mhoogenbosch/PiPup#install",
        )

    async def async_screen_on(self) -> dict[str, Any]:
        """Wake the screen: the app first, then KEYCODE_WAKEUP over ADB if it stayed off.

        App >= 0.32.0-beta.3 waits up to 3 s for the screen and answers `reached`; on a
        TCL (Android 11) the app's wake attempt left the screen off (PiPup #83). An ADB
        key wakes any TV, but only a TV with a tested ADB setup gets one (`adb_ready`):
        otherwise the call stays as it was, with a warning. Older apps do not answer
        `reached`, so nothing changes for them. Returns the app's /power answer.
        """
        answer = await self.client.power(POWER_STATE_ON)
        if answer.get("reached") is not False or answer.get("screenOn") is not False:
            return answer
        title = self.config_entry.title
        options = self.config_entry.options
        if not adb_ready(options, self.data or {}):
            _LOGGER.warning(
                "PiPup %s: the screen stayed off after the wake request. Set up ADB under "
                "Advanced install so Home Assistant can wake it with KEYCODE_WAKEUP",
                title,
            )
            return answer
        try:
            attempts = await self._async_adb_wake()
        except AdbError as err:
            raise PiPupError(
                f"the screen stayed off, and waking it over ADB failed: {err}"
            ) from err
        _LOGGER.debug("PiPup %s: screen woken over ADB", title)
        return {**answer, "woken_over_adb": True, "adb_wake_attempts": attempts}

    async def _async_adb_wake(self) -> int:
        """KEYCODE_WAKEUP over ADB, and once more after a short wait if still dark.

        2.1.0b2 (PiPup #95): once @Ltek's TCL did not wake within 30 s, and the next
        try worked. After the first key the app's /state says whether the screen is
        on; an unknown answer (the app not reachable yet) also gets the second key,
        which does nothing to a screen that is on. Returns the keys sent; raises
        AdbError.
        """
        host, options = self.client.host, self.config_entry.options
        await async_adb_key(self.hass, host, options, KEYCODE_WAKEUP)
        await asyncio.sleep(ADB_WAKE_RETRY_DELAY)
        if await self._async_screen_on_now() is True:
            return 1
        _LOGGER.debug(
            "PiPup %s: still dark after KEYCODE_WAKEUP; sending it once more",
            self.config_entry.title,
        )
        await async_adb_key(self.hass, host, options, KEYCODE_WAKEUP)
        return 2

    async def _async_screen_on_now(self) -> bool | None:
        """The app's screenOn right now; None when it cannot tell."""
        try:
            state = await self.client.state()
        except PiPupError:
            return None
        value = state.get("screenOn") if isinstance(state, dict) else None
        return value if isinstance(value, bool) else None

    async def async_send_key(self, key: str) -> dict[str, Any]:
        """Send a key to the TV: through the app where it can, else over ADB.

        1.32.0b4 (PiPup #83): app >= 0.32.0-beta.4 sends a media key straight to the
        session of the app that plays (MediaController transport controls). Without a
        session - no media access, nothing reported, an older app - the app can only
        hand Android a media-button event, and Plex ignored that on @Ltek's TCL. ADB
        presses the key in the app on screen, as the remote does. Only on a TV with a
        tested ADB setup (`adb_ready`): elsewhere the app sends it.

        2.1.0b1 (PiPup #95): the remote's other buttons. A key the app lists in
        /state.control.keys goes through the app (D-pad/OK on Android 13+, close_dialogs
        up to Android 11, home/back with the accessibility service); volume goes through
        the app's /volume; `wakeup` wakes without pressing anything; any other key, or a
        `KEYCODE_*` name, goes over ADB on a TV with a tested ADB setup, and otherwise
        fails with a hint. Returns the app's answer, or one with `via: adb`.
        """
        key = KEY_ALIASES.get(key, key)
        data = self.data or {}
        options = self.config_entry.options
        if key in ADB_MEDIA_KEYS:
            media = data.get("media")
            session = (
                isinstance(media, dict)
                and media.get("access") is True
                and bool(media.get("package"))
            )
            if session or not adb_ready(options, data):
                answer = await self.client.key(key)
                if answer.get("session") is False:
                    # 2.1.0b3 (PiPup #95): app >= 1.1.0-beta.3 says no session took the key,
                    # so the 200 only means it was sent. ADB presses it in the app on screen
                    # where it can; otherwise say so instead of a quiet success.
                    if adb_ready(options, data):
                        return await self._async_adb_key(key, ADB_MEDIA_KEYS[key])
                    _LOGGER.warning(
                        "PiPup %s: %s was sent as a media key, but no media session took it; "
                        "the app on screen may ignore it",
                        self.config_entry.title, key,
                    )
                return answer
            return await self._async_adb_key(key, ADB_MEDIA_KEYS[key])
        # 2.1.0b1 (PiPup #95): the remote's other buttons
        if key == "wakeup":
            return await self._async_wakeup()
        if key in ("volume_up", "volume_down", "mute"):
            # the app's /volume (0.29.0) needs no ADB and shows the volume bar
            if key == "mute":
                return await self.client.volume(mute="toggle")
            return await self.client.volume(step="up" if key == "volume_up" else "down")
        if key in self._app_keys():
            # what the app can do now: D-pad/OK on Android 13+, close_dialogs up to
            # Android 11, home/back with the accessibility service
            return await self.client.key(key)
        if key == "close_dialogs":
            return await self._async_adb_close_dialogs()
        if key == "screensaver":
            return await self._async_adb_screensaver()
        adb_key = ADB_NAMED_KEYS.get(key, key)
        if not valid_adb_keycode(adb_key):
            raise PiPupError(f"unknown key {key}")
        return await self._async_adb_key(key, adb_key)

    def _app_keys(self) -> list[str]:
        """The keys the app says it can send right now (/state.control.keys, app >= 0.29.0)."""
        control = (self.data or {}).get("control")
        keys = control.get("keys") if isinstance(control, dict) else None
        return [k for k in keys if isinstance(k, str)] if isinstance(keys, list) else []

    def _require_adb(self, what: str) -> None:
        """Raise when this TV has no tested ADB setup (2.1.0b1, PiPup #95).

        Opening ADB on a TV that does not know our key shows "Allow debugging?" to
        whoever is watching, so a service call never does that by itself.
        """
        if not adb_ready(self.config_entry.options, self.data or {}):
            raise PiPupError(
                f"{what} needs ADB on this TV: the app cannot do it itself. Set up ADB "
                "under the integration's options, Advanced install (install method ADB)"
            )

    async def _async_adb_key(self, key: str, keycode: str) -> dict[str, Any]:
        """Press `keycode` over ADB, as the remote does."""
        self._require_adb(key)
        try:
            await async_adb_key(self.hass, self.client.host, self.config_entry.options, keycode)
        except AdbError as err:
            raise PiPupError(f"{key} over ADB failed: {err}") from err
        _LOGGER.debug("PiPup %s: %s sent over ADB", self.config_entry.title, keycode)
        if key == keycode or key in ADB_MEDIA_KEYS:
            # media keys keep the 1.32.0b4 answer
            return {"ok": True, "message": f"sent {key} over ADB", "via": "adb"}
        return {"ok": True, "message": f"sent {key} over ADB", "via": "adb", "keycode": keycode}

    async def _async_adb_close_dialogs(self) -> dict[str, Any]:
        """Close the system dialogs over ADB: since Android 12 only the shell may."""
        self._require_adb("close_dialogs")
        try:
            out = await async_adb_close_dialogs(
                self.hass, self.client.host, self.config_entry.options
            )
        except AdbError as err:
            raise PiPupError(f"close_dialogs over ADB failed: {err}") from err
        _LOGGER.debug("PiPup %s: close_dialogs over ADB: %s", self.config_entry.title, out)
        return {"ok": True, "message": "closed the system dialogs over ADB", "via": "adb"}

    async def _async_adb_screensaver(self) -> dict[str, Any]:
        """Start the screensaver over ADB (2.1.0b3, PiPup #95): an app cannot."""
        self._require_adb("screensaver")
        try:
            out = await async_adb_screensaver(
                self.hass, self.client.host, self.config_entry.options
            )
        except AdbError as err:
            raise PiPupError(f"screensaver over ADB failed: {err}") from err
        if "Error" in out:
            # `am start` exits 0 when the activity does not exist; it says so in its output
            raise PiPupError(f"this TV did not start its screensaver: {out.strip()}")
        _LOGGER.debug("PiPup %s: screensaver over ADB: %s", self.config_entry.title, out)
        return {"ok": True, "message": "started the screensaver over ADB", "via": "adb"}

    async def _async_wakeup(self) -> dict[str, Any]:
        """Wake the screen and end the screensaver, without pressing anything else.

        2.1.0b1 (PiPup #95). App >= 1.1.0 knows the `wakeup` key and does nothing when
        the screen is on without a screensaver (its wake activity could pause the app
        on screen). An older app only gets /power on when the screen is off or a
        screensaver runs. The screen still off: KEYCODE_WAKEUP over ADB, on a TV with
        a tested ADB setup.
        """
        data = self.data or {}
        if "wakeup" in self._app_keys():
            answer = await self.client.key("wakeup")
        elif data.get("screenOn") is False or data.get("dreaming") is True:
            answer = await self.client.power(POWER_STATE_ON)
        else:
            return {"ok": True, "message": "the screen is on already", "woke": False,
                    "screenOn": True}
        if answer.get("screenOn") is not False:
            return answer
        if not adb_ready(self.config_entry.options, data):
            _LOGGER.warning(
                "PiPup %s: the screen stayed off after the wake request. Set up ADB under "
                "Advanced install so Home Assistant can wake it with KEYCODE_WAKEUP",
                self.config_entry.title,
            )
            return answer
        try:
            attempts = await self._async_adb_wake()
        except AdbError as err:
            raise PiPupError(f"wakeup over ADB failed: {err}") from err
        _LOGGER.debug("PiPup %s: woken over ADB", self.config_entry.title)
        return {**answer, "woken_over_adb": True, "adb_wake_attempts": attempts}

    async def async_screen_off(self) -> dict[str, Any]:
        """Turn the screen off: the app's /power off, or KEYCODE_SLEEP over ADB.

        2.1.0b1 (PiPup #95): with the option *Turn off with the sleep key over ADB*
        (Advanced install), the sleep key the remote's power button sends. The app's
        lockNow put a TCL in a deep sleep that only the physical remote woke it from.
        Without a tested ADB setup the option is refused when saving; should that setup
        be gone since, the app's route is used.
        """
        options = self.config_entry.options
        if options.get(CONF_SLEEP_OVER_ADB) is True and adb_ready(options, self.data or {}):
            answer = await self._async_adb_key("sleep", KEYCODE_SLEEP)
            return {**answer, "state": "off"}
        return await self.client.power(POWER_STATE_OFF)

    def _check_grants(self, data: dict[str, Any]) -> None:
        """A grant went missing (reinstall): set it back over ADB, if allowed."""
        permissions = data.get("permissions")
        update = data.get("update") or {}
        installing = self.adb_installing or update.get("installing") or update.get("phase")
        missing = missing_grants(
            permissions, self._accessibility_was_on, self._accessibility_unfinished
        )
        if isinstance(permissions, dict):
            if permissions.get("accessibility"):
                self._accessibility_was_on = True
                self._accessibility_unfinished = False
            elif permissions.get("accessibility") is False and not missing and not installing:
                self._accessibility_was_on = False  # switched off by hand: leave it off
        if not self.config_entry.options.get(CONF_ADB_REGRANT) or is_variant(data):
            return  # off, or another PiPup app: its permissions are not ours to set
        if "accessibility" in missing:
            # lost with another grant: a loss until the app reports it on, also when the
            # other grant comes back first (a heal under way, an install that breaks off)
            self._accessibility_unfinished = True
        if not missing:
            self._regrant_refused = False  # all back: a later loss gets a new round
            if self._regrant_stopped:  # set back by someone: start over
                self.reset_regrant()
            self._clear_regrant_issue()  # also one from before a reload
            return
        if self._regranting or self._regrant_stopped or self._regrant_refused:
            return
        if installing:
            return  # an install sets the grants itself when it is done
        now = time.monotonic()
        if self._regrant_at and now - self._regrant_at < REGRANT_MIN_INTERVAL:
            return
        if (
            self._regrant_healed_at is None
            or now - self._regrant_healed_at >= REGRANT_LOST_AGAIN_SECONDS
        ):
            self._regrant_heals = 0
        if self._regrant_heals >= REGRANT_MAX_HEALS:
            self._stop_regrant(missing)
            return
        self._clear_regrant_issue()
        self._regranting = True
        self._regrant_at = now
        self.config_entry.async_create_background_task(
            self.hass, self._async_regrant(missing), f"pipup regrant {self.client.host}"
        )

    async def _async_regrant(self, missing: list[str]) -> None:
        """Connect over ADB, set the grants back, then read the state again."""
        result = "error"
        try:
            async with PiPupAdb(
                self.hass, self.client.host, self.config_entry.options
            ) as adb:
                await adb.connect(REGRANT_AUTH_TIMEOUT)
                await adb.regrant(accessibility="accessibility" in missing)
            result = "ok"
            self._regrant_healed_at = time.monotonic()
            self._regrant_heals += 1
            _LOGGER.info(
                "PiPup %s: set missing grants back over ADB: %s",
                self.config_entry.title, ", ".join(missing),
            )
        except AdbError as err:
            result = err.reason
            self._regrant_refused = result == "not_authorized"
            # retried every 10 minutes: say the same thing once
            repeated = (self.last_regrant or {}).get("result") == result
            _LOGGER.log(
                logging.DEBUG if repeated else logging.WARNING,
                "PiPup %s: cannot set missing grants (%s) over ADB: %s",
                self.config_entry.title, ", ".join(missing), err,
            )
        except Exception:  # noqa: BLE001 - a background task: nobody else reports it
            _LOGGER.exception(
                "PiPup %s: setting missing grants (%s) over ADB failed",
                self.config_entry.title, ", ".join(missing),
            )
        finally:
            self._regranting = False
            self.last_regrant = {"missing": missing, "result": result}
        if result == "ok":
            await self.async_refresh_soon()

    def _stop_regrant(self, missing: list[str]) -> None:
        """The grants keep disappearing: no more heals until they are back, and say so."""
        self._regrant_stopped = True
        _LOGGER.warning(
            "PiPup %s: grants (%s) keep disappearing after they were set back; stopped",
            self.config_entry.title, ", ".join(missing),
        )
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{ISSUE_REGRANT_STOPPED}_{self.config_entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_REGRANT_STOPPED,
            translation_placeholders={
                "name": self.config_entry.title,
                "times": str(REGRANT_MAX_HEALS),
            },
            learn_more_url="https://github.com/mhoogenbosch/ha-pipup#lost-permissions-set-back-over-adb",
        )

    def reset_regrant(self) -> None:
        """Start over: the grants are back after a stop, or the option or port changed."""
        self._regrant_at = 0.0
        self._regrant_refused = False
        self._regrant_healed_at = None
        self._regrant_heals = 0
        self._regrant_stopped = False
        self._clear_regrant_issue()

    def _clear_regrant_issue(self) -> None:
        ir.async_delete_issue(
            self.hass, DOMAIN, f"{ISSUE_REGRANT_STOPPED}_{self.config_entry.entry_id}"
        )

    async def async_refresh_soon(self) -> None:
        """Refresh state right after a show/dismiss call.

        Deliberately ``async_refresh`` and not ``async_request_refresh``: the latter is
        debounced (10 s cooldown), so whenever the regular poll ran recently the
        "immediate" refresh was postponed and the popup sensor showed the previous
        popup — or none — for up to a full poll interval. An automation reacting to a
        popup within seconds of showing it needs the real state now; one extra
        /state round-trip per show/dismiss is cheap. The short settle delay is for
        the app, which replies before the popup exists (see POST_CALL_SETTLE_SECONDS).
        """
        await asyncio.sleep(POST_CALL_SETTLE_SECONDS)
        await self.async_refresh()
