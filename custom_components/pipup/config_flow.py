"""Config flow for the PiPup integration."""
from __future__ import annotations

from typing import Any

import logging
import re
import secrets

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    DeviceFilterSelectorConfig,
    DeviceSelector,
    DeviceSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TimeSelector,
)
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from homeassistant.util import slugify

from .adb import AdbError, PiPupAdb, adb_ready, effective_method, requires_remote
from .api import PiPupClient, PiPupError, PiPupUnsupportedError
from .parent import PARENT_DOMAINS
from .const import (
    LEGACY_CONF_ADB_KEY,
    CONF_ADB_PORT,
    CONF_ADB_REGRANT,
    CONF_ADVANCED_INSTALL,
    CONF_AUTO_UPDATE,
    CONF_BETA_UPDATES,
    CONF_CLICK_PACKAGES,
    CONF_FOREGROUND_APP,
    CONF_WATCH_KEYS,
    CONF_WATCH_NEXT,
    CONF_INSTALL_METHOD,
    CONF_MEDIA_ACCESS,
    CONF_SCREEN_TOKEN,
    CONF_SCREENSHOT,
    CONF_SLEEP_OVER_ADB,
    FOREGROUND_SCREEN_MIN_APP_VERSION,
    WATCH_NEXT_MIN_APP_VERSION,
    MEDIA_CLICK_MIN_APP_VERSION,
    CONF_QUIET_END,
    CONF_QUIET_START,
    DEFAULT_QUIET_END,
    DEFAULT_QUIET_START,
    INSTALL_METHOD_APP,
    DEFAULT_ADB_PORT,
    DEFAULT_INSTALL_METHOD,
    INSTALL_METHOD_ADB,
    INSTALL_METHODS,
    ANIMATIONS,
    STACKS,
    VIDEO_DECODERS,
    CONF_DEFAULT_BACKGROUND_COLOR,
    CONF_DEFAULT_BORDER_COLOR,
    CONF_DEFAULT_BORDER_WIDTH,
    CONF_DEFAULT_CORNER_RADIUS,
    CONF_DEFAULT_DURATION,
    CONF_DEFAULT_ICON_POSITION,
    CONF_DEFAULT_ICON_WIDTH,
    CONF_DEFAULT_MEDIA_HEIGHT,
    CONF_DEFAULT_MEDIA_WIDTH,
    CONF_DEFAULT_MESSAGE_COLOR,
    CONF_DEFAULT_MESSAGE_SIZE,
    CONF_DEFAULT_ANIMATION,
    CONF_DEFAULT_STACK,
    CONF_DEFAULT_VIDEO_DECODER,
    CONF_DEFAULT_BUTTON_SIZE,
    CONF_DEFAULT_POPUP_WIDTH,
    CONF_DEFAULT_DISMISS_SCREENSAVER,
    CONF_DEFAULT_MUTED,
    CONF_DEFAULT_SOUND,
    CONF_DEFAULT_POSITION,
    CONF_DEFAULT_TITLE_COLOR,
    CONF_DEFAULT_TITLE_SIZE,
    CONF_NAME_SUFFIX,
    CONF_OVERLAY_PAGES,
    CONF_OVERLAY_POPUP_ID,
    CONF_PARENT_DEVICE,
    CONF_SCAN_INTERVAL,
    CONF_UPDATE_SOURCE,
    DEFAULT_ICON_POSITION,
    DEFAULT_UPDATE_SOURCE,
    DEFAULT_PORT,
    DEFAULT_POSITION,
    DOMAIN,
    ICON_POSITIONS,
    POSITIONS,
    SUBENTRY_OVERLAY,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=65535)
        ),
        vol.Optional(CONF_NAME): str,
        vol.Optional(CONF_NAME_SUFFIX): str,
    }
)


class PiPupConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for PiPup."""

    VERSION = 1
    # 1.2 (2.2.0): the adb_key option is gone; see async_migrate_entry
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Initialize discovery state."""
        self._host: str | None = None
        self._port: int = DEFAULT_PORT
        self._name: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]

            client = PiPupClient(async_get_clientsession(self.hass), host, port)
            try:
                state = await client.state()
            except PiPupUnsupportedError:
                errors["base"] = "unsupported_version"
            except PiPupError:
                errors["base"] = "cannot_connect"
            else:
                # app >= 0.2.5 reports a stable id: use it so the entry
                # follows the device across DHCP address changes
                await self.async_set_unique_id(state.get("id") or f"{host}:{port}")
                # the entry's update listener reloads on a new address; HA 2026.12
                # no longer reloads an entry that has an update listener (#55)
                self._abort_if_unique_id_configured(
                    updates={CONF_HOST: host, CONF_PORT: port}, reload_on_update=False
                )
                # entries created before the app reported ids match on host
                self._async_abort_entries_match({CONF_HOST: host})

                title = user_input.get(CONF_NAME) or f"PiPup {host}"
                options = {}
                if suffix := (user_input.get(CONF_NAME_SUFFIX) or "").strip():
                    options[CONF_NAME_SUFFIX] = suffix
                return self.async_create_entry(
                    title=title,
                    data={CONF_HOST: host, CONF_PORT: port},
                    options=options,
                    description_placeholders={
                        "version": state.get("version", "?")
                    },
                )

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
        )

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Handle a TV discovered over mDNS (_pipup._tcp)."""
        host = discovery_info.host
        port = discovery_info.port or DEFAULT_PORT
        properties = discovery_info.properties

        # the app advertises its stable id and device name as TXT records
        device_id = properties.get("id")
        await self.async_set_unique_id(device_id or f"{host}:{port}")

        # A discovered address cannot be taken at face value. Android TVs register
        # their mDNS service under the *device* hostname, and those collide: several
        # sticks here claim `Android.local`, `Android-4.local`, ... - so resolving one
        # TV's service can hand back another TV's address. That happened in the field:
        # an entry silently started polling (and showing popups on) a different TV,
        # with its own correct device id in the TXT record.
        #
        # So before moving an existing entry to a new address, ask the device at that
        # address who it is.
        if device_id and not await self._async_host_confirms_id(host, port, device_id):
            return self.async_abort(reason="address_mismatch")

        # the entry's update listener reloads on a new address; HA 2026.12 no longer
        # reloads an entry that has an update listener (#55)
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: host, CONF_PORT: port}, reload_on_update=False
        )
        # entries created before the app reported ids still key on host:port
        self._async_abort_entries_match({CONF_HOST: host})

        self._host = host
        self._port = port
        self._name = properties.get("name") or host
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_zeroconf_confirm()

    async def _async_host_confirms_id(
        self, host: str, port: int, device_id: str
    ) -> bool:
        """Ask the device at host:port whether it really is device_id.

        Only asked when an entry for this id already exists at a *different* address -
        the case where trusting a bad mDNS resolution silently moves an entry onto
        another TV. A device that cannot be reached right now also answers "no", which
        just means the entry keeps its current address until the next announcement.
        """
        entry = next(
            (e for e in self._async_current_entries() if e.unique_id == device_id),
            None,
        )
        if entry is None or entry.data.get(CONF_HOST) == host:
            return True  # nothing to move
        client = PiPupClient(async_get_clientsession(self.hass), host, port)
        try:
            state = await client.state()
        except PiPupError:
            return False
        return state.get("id") == device_id

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm adding a discovered TV."""
        assert self._host is not None
        errors: dict[str, str] = {}

        if user_input is not None:
            client = PiPupClient(
                async_get_clientsession(self.hass), self._host, self._port
            )
            try:
                state = await client.state()
            except PiPupUnsupportedError:
                errors["base"] = "unsupported_version"
            except PiPupError:
                errors["base"] = "cannot_connect"
            else:
                # Same mDNS hostname collision as in async_step_zeroconf: creating the
                # entry against the wrong address would give this TV another TV's id.
                reported = state.get("id")
                if reported and self.unique_id and reported != self.unique_id:
                    return self.async_abort(reason="address_mismatch")
                options = {}
                if suffix := (user_input.get(CONF_NAME_SUFFIX) or "").strip():
                    options[CONF_NAME_SUFFIX] = suffix
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME) or f"PiPup {self._name}",
                    data={CONF_HOST: self._host, CONF_PORT: self._port},
                    options=options,
                )

        return self.async_show_form(
            step_id="zeroconf_confirm",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_NAME): str,
                    vol.Optional(CONF_NAME_SUFFIX): str,
                }
            ),
            description_placeholders={"name": self._name or "", "host": self._host},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Create the options flow."""
        return PiPupOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Overlays are subentries of the TV entry."""
        return {SUBENTRY_OVERLAY: OverlaySubentryFlow}


class OverlaySubentryFlow(ConfigSubentryFlow):
    """Add or rename an overlay. Its popup id is fixed at creation."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Name a new overlay."""
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            base = slugify(name)[:48]
            if not base:
                errors[CONF_NAME] = "invalid_overlay_name"
            else:
                taken = {
                    sub.data.get(CONF_OVERLAY_POPUP_ID)
                    for sub in self._get_entry().subentries.values()
                }
                popup_id, n = base, 2
                while popup_id in taken:
                    popup_id, n = f"{base}_{n}", n + 1
                return self.async_create_entry(
                    title=name, data={CONF_OVERLAY_POPUP_ID: popup_id}
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_NAME): str}),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Rename an overlay (the popup id stays)."""
        subentry = self._get_reconfigure_subentry()
        if user_input is not None and user_input[CONF_NAME].strip():
            return self.async_update_and_abort(
                self._get_entry(), subentry, title=user_input[CONF_NAME].strip()
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {vol.Required(CONF_NAME, default=subentry.title): str}
            ),
        )


# Saving the Advanced install section tests the ADB connection. The first attempt
# only needs to get the "Allow debugging?" prompt onto the TV; the retry after the
# user was told to accept it waits long enough to press OK with the remote.
ADB_TEST_AUTH_TIMEOUT = 2.0
ADB_AUTHORIZE_AUTH_TIMEOUT = 30.0
# the fields whose change re-tests ADB (the quiet window does not need that)
_ADVANCED_INSTALL_DEFAULTS = {
    CONF_INSTALL_METHOD: DEFAULT_INSTALL_METHOD,
    CONF_ADB_PORT: DEFAULT_ADB_PORT,
    CONF_AUTO_UPDATE: False,
    CONF_ADB_REGRANT: False,
}

# the grants only ADB can give, with what a TV has before this form touched them
_GRANT_DEFAULTS = {
    CONF_MEDIA_ACCESS: False,
    CONF_CLICK_PACKAGES: "",
    CONF_FOREGROUND_APP: False,
    CONF_WATCH_NEXT: False,
    CONF_SCREENSHOT: False,
    CONF_WATCH_KEYS: "",
}

_UPDATE_SOURCE_RE = re.compile(
    r"^(off|github:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+|https?://\S+)$"
)
# an Android package name: at least two segments
_PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
# ADB errors that are about the connection; anything after it is "the TV said no"
_CONNECT_ERRORS = {"cannot_connect", "not_authorized", "key_unreadable"}


def parse_click_packages(value: str) -> tuple[list[str], list[str]]:
    """The click list as entered: (valid packages in order, invalid entries).

    Commas, spaces and new lines all separate; duplicates are dropped.
    """
    valid: list[str] = []
    invalid: list[str] = []
    for part in re.split(r"[\s,]+", value or ""):
        if not part:
            continue
        if not _PACKAGE_RE.match(part):
            invalid.append(part)
        elif part not in valid:
            valid.append(part)
    return valid, invalid


# the app's own rules for its watch list (Watch.parse): kind:name, at most 32
_WATCH_RE = re.compile(r"^(prop|system|secure|global):[A-Za-z0-9._-]{1,128}$")
WATCH_MAX = 32


def parse_watch_keys(value: str) -> tuple[list[str], list[str]]:
    """The TV values to follow as entered: (valid entries in order, invalid ones).

    Separated like the click list. An entry over the app's maximum counts as invalid.
    """
    valid: list[str] = []
    invalid: list[str] = []
    for part in re.split(r"[\s,]+", value or ""):
        kind, colon, name = part.partition(":")
        entry = f"{kind.lower()}{colon}{name}"
        if not entry or entry in valid:
            continue
        if not _WATCH_RE.match(entry) or len(valid) == WATCH_MAX:
            invalid.append(part)
        else:
            valid.append(entry)
    return valid, invalid


class PiPupOptionsFlow(OptionsFlow):
    """Options flow: polling, entity names and per-device popup defaults."""

    # options waiting for the ADB prompt to be accepted on the TV
    _pending: dict[str, Any]
    # whether those options also carry media access / click list changes to apply
    _pending_grants: bool = False

    def _device_data(self) -> dict[str, Any]:
        coordinator = getattr(self.config_entry, "runtime_data", None)
        return (coordinator.data if coordinator else None) or {}

    def _needs_adb(self, options: dict[str, Any]) -> bool:
        """Whether these options use ADB on this TV: Install button or regrant."""
        return bool(options.get(CONF_ADB_REGRANT)) or (
            effective_method(options, self._device_data()) == INSTALL_METHOD_ADB
        )

    def _auto_update_needs_adb(self, options: dict[str, Any]) -> bool:
        """Automatic updates with the app's own update on a TV that needs the remote."""
        data = self._device_data()
        return (
            bool(options.get(CONF_AUTO_UPDATE))
            and effective_method(options, data) == INSTALL_METHOD_APP
            and requires_remote(data)
        )

    async def _test_adb(self, options: dict[str, Any], auth_timeout: float) -> str | None:
        """Connect once; None when it works, else the error key."""
        try:
            async with PiPupAdb(
                self.hass, self.config_entry.data[CONF_HOST], options
            ) as adb:
                await adb.connect(auth_timeout)
        except AdbError as err:
            return f"adb_{err.reason}"
        return None

    def _grants_changed(self, options: dict[str, Any]) -> bool:
        """Whether an ADB-only grant differs from what is stored."""
        stored = self.config_entry.options
        return any(
            options.get(key, default) != stored.get(key, default)
            for key, default in _GRANT_DEFAULTS.items()
        )

    def _grants_unsupported(self, options: dict[str, Any]) -> str | None:
        """Error key when the app on this TV is known to be too old for a grant."""
        from .services import _needs_newer_app  # local: services imports a lot

        version = self._device_data().get("version")
        stored = self.config_entry.options
        if (
            options.get(CONF_FOREGROUND_APP) and not stored.get(CONF_FOREGROUND_APP)
        ) or (options.get(CONF_SCREENSHOT) and not stored.get(CONF_SCREENSHOT)):
            # switching one on; switching off stays possible on any app
            if _needs_newer_app(FOREGROUND_SCREEN_MIN_APP_VERSION, version):
                return "foreground_screen_needs_app"
        if options.get(CONF_WATCH_NEXT) and not stored.get(CONF_WATCH_NEXT):
            if _needs_newer_app(WATCH_NEXT_MIN_APP_VERSION, version):
                return "watch_next_needs_app"
        new_list = options.get(CONF_WATCH_KEYS, "") != stored.get(CONF_WATCH_KEYS, "")
        if new_list and options[CONF_WATCH_KEYS] and "watch" not in self._device_data():
            return "watch_keys_needs_app"
        if _needs_newer_app(MEDIA_CLICK_MIN_APP_VERSION, version):
            return "media_click_needs_app"
        return None

    async def _apply_grants(
        self, options: dict[str, Any], auth_timeout: float
    ) -> str | None:
        """Apply the changed media access / click list over ADB; None when done.

        Only what changed is sent: a grant the user gave with install.sh stays as it
        is until this form changes it.
        """
        stored = self.config_entry.options
        try:
            async with PiPupAdb(
                self.hass, self.config_entry.data[CONF_HOST], options
            ) as adb:
                await adb.connect(auth_timeout)
                media = options.get(CONF_MEDIA_ACCESS, False)
                if media != stored.get(CONF_MEDIA_ACCESS, False):
                    await adb.set_media_access(media)
                click = options.get(CONF_CLICK_PACKAGES, "")
                screen = bool(options.get(CONF_SCREENSHOT, False))
                if click != stored.get(CONF_CLICK_PACKAGES, ""):
                    packages = parse_click_packages(click)[0]
                    if screen:
                        # the screenshot uses the control service too: an emptied list
                        # must not switch it off
                        await adb.set_click_packages(packages, keep_service=True)
                    else:
                        await adb.set_click_packages(packages)
                foreground = options.get(CONF_FOREGROUND_APP, False)
                if foreground != stored.get(CONF_FOREGROUND_APP, False):
                    await adb.set_usage_access(foreground)
                watch_next = options.get(CONF_WATCH_NEXT, False)
                if watch_next != stored.get(CONF_WATCH_NEXT, False):
                    await adb.set_watch_next(watch_next)
                watch_keys = options.get(CONF_WATCH_KEYS, "")
                # an app without it has nothing to clear
                if watch_keys != stored.get(CONF_WATCH_KEYS, "") and (
                    watch_keys or "watch" in self._device_data()
                ):
                    await adb.set_watch_keys(parse_watch_keys(watch_keys)[0])
                if screen != bool(stored.get(CONF_SCREENSHOT, False)):
                    await adb.set_screen_token(
                        options.get(CONF_SCREEN_TOKEN, "") if screen else "",
                        keep_service=bool(click),
                    )
        except AdbError as err:
            if err.reason in _CONNECT_ERRORS:
                return f"adb_{err.reason}"
            _LOGGER.warning(
                "PiPup %s: applying the changed grants over ADB failed: %s",
                self.config_entry.title, err,
            )
            return "adb_grant_failed"
        return None

    async def async_step_adb_authorize(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for "Allow debugging from this computer?" to be accepted on the TV."""
        errors: dict[str, str] = {}
        if user_input is not None:
            check = self._apply_grants if self._pending_grants else self._test_adb
            error = await check(self._pending, ADB_AUTHORIZE_AUTH_TIMEOUT)
            if error is None:
                return self.async_create_entry(title="", data=self._pending)
            errors["base"] = error
        return self.async_show_form(
            step_id="adb_authorize",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={"host": self.config_entry.data[CONF_HOST]},
        )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}
        # after an ADB error: show what was entered, not what is stored
        entered: dict[str, Any] | None = None
        if user_input is not None and not _UPDATE_SOURCE_RE.match(
            (user_input.get(CONF_UPDATE_SOURCE) or DEFAULT_UPDATE_SOURCE).strip()
        ):
            # checked here, not in the schema: a vol.Match cannot be serialized for the UI
            errors[CONF_UPDATE_SOURCE] = "invalid_update_source"
            user_input = None
        if user_input is not None:
            # merge into the existing options: keys not in this form
            # (applied-suffix marker) must survive
            options = dict(self.config_entry.options)
            options[CONF_SCAN_INTERVAL] = user_input.get(CONF_SCAN_INTERVAL, 15)
            options[CONF_UPDATE_SOURCE] = (
                user_input.get(CONF_UPDATE_SOURCE) or DEFAULT_UPDATE_SOURCE
            ).strip()
            if parent := user_input.get(CONF_PARENT_DEVICE):
                options[CONF_PARENT_DEVICE] = parent
            else:
                options.pop(CONF_PARENT_DEVICE, None)  # empty: find it automatically
            options[CONF_NAME_SUFFIX] = (
                user_input.get(CONF_NAME_SUFFIX) or ""
            ).strip()
            options[CONF_OVERLAY_PAGES] = (
                user_input.get(CONF_OVERLAY_PAGES) or ""
            ).strip()
            options[CONF_DEFAULT_POSITION] = user_input.get(
                CONF_DEFAULT_POSITION, DEFAULT_POSITION
            )
            options[CONF_DEFAULT_DURATION] = user_input.get(
                CONF_DEFAULT_DURATION, 30
            )
            options[CONF_DEFAULT_MUTED] = user_input.get(CONF_DEFAULT_MUTED, True)
            options[CONF_DEFAULT_DISMISS_SCREENSAVER] = user_input.get(
                CONF_DEFAULT_DISMISS_SCREENSAVER, True
            )
            # 0 = no default (classic look)
            options[CONF_DEFAULT_BUTTON_SIZE] = user_input.get(CONF_DEFAULT_BUTTON_SIZE, 0)
            # 2.1.0b3 (PiPup #101): 0 = the width follows the content
            options[CONF_DEFAULT_POPUP_WIDTH] = int(user_input.get(CONF_DEFAULT_POPUP_WIDTH, 0))
            options[CONF_DEFAULT_ANIMATION] = user_input.get(CONF_DEFAULT_ANIMATION, "none")
            options[CONF_DEFAULT_STACK] = user_input.get(CONF_DEFAULT_STACK, "none")
            # 1.32.0b4 (ha-pipup #60): auto = the app decides
            options[CONF_DEFAULT_VIDEO_DECODER] = user_input.get(
                CONF_DEFAULT_VIDEO_DECODER, "auto"
            )
            sound = (user_input.get(CONF_DEFAULT_SOUND) or "").strip()
            if sound:
                options[CONF_DEFAULT_SOUND] = sound
            else:
                options.pop(CONF_DEFAULT_SOUND, None)
            options[CONF_DEFAULT_MEDIA_WIDTH] = user_input.get(
                CONF_DEFAULT_MEDIA_WIDTH, 640
            )
            options[CONF_DEFAULT_MEDIA_HEIGHT] = user_input.get(
                CONF_DEFAULT_MEDIA_HEIGHT, 360
            )
            options[CONF_DEFAULT_ICON_POSITION] = user_input.get(
                CONF_DEFAULT_ICON_POSITION, DEFAULT_ICON_POSITION
            )
            options[CONF_DEFAULT_ICON_WIDTH] = user_input.get(
                CONF_DEFAULT_ICON_WIDTH, 0
            )
            options[CONF_DEFAULT_TITLE_SIZE] = user_input.get(
                CONF_DEFAULT_TITLE_SIZE, 0
            )
            options[CONF_DEFAULT_MESSAGE_SIZE] = user_input.get(
                CONF_DEFAULT_MESSAGE_SIZE, 0
            )
            # colors: empty = no default (app decides)
            for key in (
                CONF_DEFAULT_TITLE_COLOR,
                CONF_DEFAULT_MESSAGE_COLOR,
                CONF_DEFAULT_BACKGROUND_COLOR,
                CONF_DEFAULT_BORDER_COLOR,
            ):
                value = (user_input.get(key) or "").strip()
                if value:
                    options[key] = value
                else:
                    options.pop(key, None)
            # Border width and corner radius have no "0 means unset" escape - 0 is a
            # real value there (no border / square corners). An empty field therefore
            # removes the default instead of storing a zero.
            for key in (CONF_DEFAULT_BORDER_WIDTH, CONF_DEFAULT_CORNER_RADIUS):
                value = user_input.get(key)
                if value is None:
                    options.pop(key, None)
                else:
                    options[key] = value
            advanced = user_input.get(CONF_ADVANCED_INSTALL) or {}
            options[CONF_INSTALL_METHOD] = advanced.get(
                CONF_INSTALL_METHOD, DEFAULT_INSTALL_METHOD
            )
            options[CONF_ADB_PORT] = int(advanced.get(CONF_ADB_PORT, DEFAULT_ADB_PORT))
            # 2.2.0: the ADB key choice is gone (always PiPup's own key)
            options.pop(LEGACY_CONF_ADB_KEY, None)
            options[CONF_AUTO_UPDATE] = bool(advanced.get(CONF_AUTO_UPDATE, False))
            options[CONF_BETA_UPDATES] = bool(advanced.get(CONF_BETA_UPDATES, False))
            options[CONF_ADB_REGRANT] = bool(advanced.get(CONF_ADB_REGRANT, False))
            options[CONF_QUIET_START] = advanced.get(CONF_QUIET_START, DEFAULT_QUIET_START)
            options[CONF_QUIET_END] = advanced.get(CONF_QUIET_END, DEFAULT_QUIET_END)
            # app >= 0.32.0 (PiPup #83): grants only ADB can give
            options[CONF_MEDIA_ACCESS] = bool(advanced.get(CONF_MEDIA_ACCESS, False))
            packages, invalid = parse_click_packages(advanced.get(CONF_CLICK_PACKAGES) or "")
            options[CONF_CLICK_PACKAGES] = ",".join(packages)
            # app >= 0.33.0 (PiPup #88, #89)
            options[CONF_FOREGROUND_APP] = bool(advanced.get(CONF_FOREGROUND_APP, False))
            options[CONF_WATCH_NEXT] = bool(advanced.get(CONF_WATCH_NEXT, False))
            options[CONF_SCREENSHOT] = bool(advanced.get(CONF_SCREENSHOT, False))
            # TV state push (PiPup #119)
            watch_keys, invalid_keys = parse_watch_keys(advanced.get(CONF_WATCH_KEYS) or "")
            # a wrong entry stays in the form as typed, to correct it
            options[CONF_WATCH_KEYS] = (
                advanced[CONF_WATCH_KEYS] if invalid_keys else ",".join(watch_keys)
            )
            # 2.1.0b1 (PiPup #95): turn off with KEYCODE_SLEEP over ADB
            options[CONF_SLEEP_OVER_ADB] = bool(advanced.get(CONF_SLEEP_OVER_ADB, False))
            if not options[CONF_SCREENSHOT]:
                options.pop(CONF_SCREEN_TOKEN, None)
            elif not options.get(CONF_SCREEN_TOKEN):
                # a new token each time it is switched on; the app answers only to it
                options[CONF_SCREEN_TOKEN] = secrets.token_urlsafe(24)
            # Test ADB only when the section changed: a sleeping Fire TV has no
            # network at all, and that must not block saving a popup default.
            changed = any(
                options[key] != self.config_entry.options.get(key, default)
                for key, default in _ADVANCED_INSTALL_DEFAULTS.items()
            )
            # Errors of this section go on the section, not on "base": "base" is shown at
            # the top of a long form, out of sight of someone who just changed a switch at
            # the bottom ("the settings do not stick", PiPup #91).
            if invalid:
                errors[CONF_ADVANCED_INSTALL] = "invalid_click_packages"
            elif invalid_keys:
                errors[CONF_ADVANCED_INSTALL] = "invalid_watch_keys"
            elif self._auto_update_needs_adb(options):
                # the update would wait for a press on the remote, at night
                errors[CONF_ADVANCED_INSTALL] = "auto_update_needs_adb"
            elif (
                options[CONF_BETA_UPDATES]
                and effective_method(options, self._device_data()) != INSTALL_METHOD_ADB
            ):
                # the app's own update only knows releases; betas need HA's ADB install
                errors[CONF_ADVANCED_INSTALL] = "beta_needs_adb"
            elif options[CONF_SLEEP_OVER_ADB] and not adb_ready(options, self._device_data()):
                # the sleep key only goes over a tested ADB setup (no "Allow debugging?"
                # prompt on a TV that someone turns off)
                errors[CONF_ADVANCED_INSTALL] = "sleep_needs_adb"
            elif self._grants_changed(options):
                # applying them connects too, so this also tests a changed ADB setup
                error = self._grants_unsupported(options) or await self._apply_grants(
                    options, ADB_TEST_AUTH_TIMEOUT
                )
                if error == "adb_not_authorized":
                    self._pending = options
                    self._pending_grants = True
                    return await self.async_step_adb_authorize()
                if error is not None:
                    errors[CONF_ADVANCED_INSTALL] = error
            elif changed and self._needs_adb(options):
                error = await self._test_adb(options, ADB_TEST_AUTH_TIMEOUT)
                if error == "adb_not_authorized":
                    self._pending = options
                    self._pending_grants = False
                    return await self.async_step_adb_authorize()
                if error is not None:
                    errors[CONF_ADVANCED_INSTALL] = error
            if not errors:
                return self.async_create_entry(title="", data=options)
            entered = options

        opts = entered or self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_SCAN_INTERVAL,
                        default=opts.get(CONF_SCAN_INTERVAL, 15),
                    ): vol.All(vol.Coerce(int), vol.Range(min=5, max=300)),
                    vol.Optional(
                        CONF_UPDATE_SOURCE,
                        default=opts.get(CONF_UPDATE_SOURCE, DEFAULT_UPDATE_SOURCE),
                    ): str,
                    vol.Optional(
                        CONF_NAME_SUFFIX,
                        description={
                            "suggested_value": opts.get(CONF_NAME_SUFFIX, "")
                        },
                    ): str,
                    vol.Optional(
                        CONF_PARENT_DEVICE,
                        description={
                            "suggested_value": opts.get(CONF_PARENT_DEVICE)
                        },
                    ): DeviceSelector(
                        DeviceSelectorConfig(
                            filter=[
                                DeviceFilterSelectorConfig(integration=domain)
                                for domain in PARENT_DOMAINS
                            ]
                        )
                    ),
                    vol.Optional(
                        CONF_OVERLAY_PAGES,
                        description={
                            "suggested_value": opts.get(CONF_OVERLAY_PAGES, "")
                        },
                    ): TextSelector(TextSelectorConfig(multiline=True)),
                    vol.Optional(
                        CONF_DEFAULT_POSITION,
                        default=opts.get(CONF_DEFAULT_POSITION, DEFAULT_POSITION),
                    ): vol.In(list(POSITIONS)),
                    vol.Optional(
                        CONF_DEFAULT_DURATION,
                        default=opts.get(CONF_DEFAULT_DURATION, 30),
                    ): vol.All(vol.Coerce(int), vol.Range(min=0, max=86400)),
                    vol.Optional(
                        CONF_DEFAULT_MUTED,
                        default=opts.get(CONF_DEFAULT_MUTED, True),
                    ): bool,
                    vol.Optional(
                        CONF_DEFAULT_SOUND,
                        description={"suggested_value": opts.get(CONF_DEFAULT_SOUND, "")},
                    ): str,
                    vol.Optional(
                        CONF_DEFAULT_DISMISS_SCREENSAVER,
                        default=opts.get(CONF_DEFAULT_DISMISS_SCREENSAVER, True),
                    ): bool,
                    vol.Optional(
                        CONF_DEFAULT_BUTTON_SIZE,
                        default=opts.get(CONF_DEFAULT_BUTTON_SIZE, 0),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0, max=96)),
                    vol.Optional(
                        CONF_DEFAULT_POPUP_WIDTH,
                        default=opts.get(CONF_DEFAULT_POPUP_WIDTH, 0),
                    ): vol.All(vol.Coerce(int), vol.Range(min=0, max=3840)),
                    vol.Optional(
                        CONF_DEFAULT_ANIMATION,
                        default=opts.get(CONF_DEFAULT_ANIMATION, "none"),
                    ): vol.In(ANIMATIONS),
                    vol.Optional(
                        CONF_DEFAULT_STACK,
                        default=opts.get(CONF_DEFAULT_STACK, "none"),
                    ): vol.In(STACKS),
                    vol.Optional(
                        CONF_DEFAULT_VIDEO_DECODER,
                        default=opts.get(CONF_DEFAULT_VIDEO_DECODER, "auto"),
                    ): vol.In(VIDEO_DECODERS),
                    vol.Optional(
                        CONF_DEFAULT_MEDIA_WIDTH,
                        default=opts.get(CONF_DEFAULT_MEDIA_WIDTH, 640),
                    ): vol.All(vol.Coerce(int), vol.Range(min=1, max=3840)),
                    vol.Optional(
                        CONF_DEFAULT_MEDIA_HEIGHT,
                        default=opts.get(CONF_DEFAULT_MEDIA_HEIGHT, 360),
                    ): vol.All(vol.Coerce(int), vol.Range(min=1, max=2160)),
                    vol.Optional(
                        CONF_DEFAULT_ICON_POSITION,
                        default=opts.get(
                            CONF_DEFAULT_ICON_POSITION, DEFAULT_ICON_POSITION
                        ),
                    ): vol.In(ICON_POSITIONS),
                    vol.Optional(
                        CONF_DEFAULT_ICON_WIDTH,
                        default=opts.get(CONF_DEFAULT_ICON_WIDTH, 0),
                    ): vol.All(vol.Coerce(int), vol.Range(min=0, max=1024)),
                    vol.Optional(
                        CONF_DEFAULT_TITLE_SIZE,
                        default=opts.get(CONF_DEFAULT_TITLE_SIZE, 0),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0, max=96)),
                    vol.Optional(
                        CONF_DEFAULT_MESSAGE_SIZE,
                        default=opts.get(CONF_DEFAULT_MESSAGE_SIZE, 0),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0, max=96)),
                    vol.Optional(
                        CONF_DEFAULT_TITLE_COLOR,
                        description={
                            "suggested_value": opts.get(CONF_DEFAULT_TITLE_COLOR, "")
                        },
                    ): str,
                    vol.Optional(
                        CONF_DEFAULT_MESSAGE_COLOR,
                        description={
                            "suggested_value": opts.get(
                                CONF_DEFAULT_MESSAGE_COLOR, ""
                            )
                        },
                    ): str,
                    vol.Optional(
                        CONF_DEFAULT_BACKGROUND_COLOR,
                        description={
                            "suggested_value": opts.get(
                                CONF_DEFAULT_BACKGROUND_COLOR, ""
                            )
                        },
                    ): str,
                    vol.Optional(
                        CONF_DEFAULT_BORDER_COLOR,
                        description={
                            "suggested_value": opts.get(CONF_DEFAULT_BORDER_COLOR, "")
                        },
                    ): str,
                    # deliberately no default=: an empty field means "no default",
                    # which is not the same as 0 (= no border / square corners)
                    vol.Optional(
                        CONF_DEFAULT_BORDER_WIDTH,
                        description={
                            "suggested_value": opts.get(CONF_DEFAULT_BORDER_WIDTH)
                        },
                    ): vol.All(vol.Coerce(int), vol.Range(min=0, max=64)),
                    vol.Optional(
                        CONF_DEFAULT_CORNER_RADIUS,
                        description={
                            "suggested_value": opts.get(CONF_DEFAULT_CORNER_RADIUS)
                        },
                    ): vol.All(vol.Coerce(float), vol.Range(min=0, max=128)),
                    vol.Optional(CONF_ADVANCED_INSTALL): section(
                        vol.Schema(
                            {
                                vol.Required(
                                    CONF_INSTALL_METHOD,
                                    default=opts.get(
                                        CONF_INSTALL_METHOD, DEFAULT_INSTALL_METHOD
                                    ),
                                ): SelectSelector(
                                    SelectSelectorConfig(
                                        options=INSTALL_METHODS,
                                        translation_key=CONF_INSTALL_METHOD,
                                        mode=SelectSelectorMode.DROPDOWN,
                                    )
                                ),
                                vol.Required(
                                    CONF_ADB_PORT,
                                    default=opts.get(CONF_ADB_PORT, DEFAULT_ADB_PORT),
                                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
                                vol.Required(
                                    CONF_ADB_REGRANT,
                                    default=opts.get(CONF_ADB_REGRANT, False),
                                ): bool,
                                vol.Required(
                                    CONF_AUTO_UPDATE,
                                    default=opts.get(CONF_AUTO_UPDATE, False),
                                ): bool,
                                vol.Required(
                                    CONF_BETA_UPDATES,
                                    default=opts.get(CONF_BETA_UPDATES, False),
                                ): bool,
                                vol.Required(
                                    CONF_QUIET_START,
                                    default=opts.get(CONF_QUIET_START, DEFAULT_QUIET_START),
                                ): TimeSelector(),
                                vol.Required(
                                    CONF_QUIET_END,
                                    default=opts.get(CONF_QUIET_END, DEFAULT_QUIET_END),
                                ): TimeSelector(),
                                vol.Required(
                                    CONF_MEDIA_ACCESS,
                                    default=opts.get(CONF_MEDIA_ACCESS, False),
                                ): bool,
                                vol.Optional(
                                    CONF_CLICK_PACKAGES,
                                    description={
                                        "suggested_value": opts.get(CONF_CLICK_PACKAGES, "")
                                    },
                                ): str,
                                vol.Required(
                                    CONF_FOREGROUND_APP,
                                    default=opts.get(CONF_FOREGROUND_APP, False),
                                ): bool,
                                vol.Required(
                                    CONF_WATCH_NEXT,
                                    default=opts.get(CONF_WATCH_NEXT, False),
                                ): bool,
                                vol.Required(
                                    CONF_SCREENSHOT,
                                    default=opts.get(CONF_SCREENSHOT, False),
                                ): bool,
                                vol.Optional(
                                    CONF_WATCH_KEYS,
                                    description={
                                        "suggested_value": opts.get(CONF_WATCH_KEYS, "")
                                    },
                                ): str,
                                vol.Required(
                                    CONF_SLEEP_OVER_ADB,
                                    default=opts.get(CONF_SLEEP_OVER_ADB, False),
                                ): bool,
                            }
                        ),
                        {"collapsed": True},
                    ),
                }
            ),
            errors=errors,
        )
