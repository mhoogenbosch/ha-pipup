"""2.1.0b3: popup width (PiPup #101), a media key no session took (PiPup #95), and starting
the screensaver over ADB (PiPup #95)."""
from __future__ import annotations

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import HomeAssistant

from custom_components.pipup.adb import (
    ADB_SCREENSAVER,
    KEY_SHELL_TIMEOUT,
    async_adb_screensaver,
    async_close_key_connection,
)
from custom_components.pipup.api import PiPupError
from custom_components.pipup.services import SEND_KEY_SCHEMA, SHOW_SCHEMA, build_device_payload

from .test_media_click import SESSION
from .test_tv_keys_95 import ADB, _coordinator

# ------------------------------------------------------------------ popup width (#101)


def test_popup_width_goes_to_the_app() -> None:
    payload = build_device_payload(SHOW_SCHEMA({"message": "hi", "popup_width": 400}), {}, None)
    assert payload["width"] == 400


def test_popup_width_default_per_tv() -> None:
    payload = build_device_payload(SHOW_SCHEMA({"message": "hi"}), {"default_popup_width": 500}, None)
    assert payload["width"] == 500


def test_popup_width_zero_overrides_the_default() -> None:
    payload = build_device_payload(
        SHOW_SCHEMA({"message": "hi", "popup_width": 0}), {"default_popup_width": 500}, None
    )
    assert "width" not in payload


def test_no_popup_width_sends_nothing() -> None:
    payload = build_device_payload(SHOW_SCHEMA({"message": "hi"}), {}, None)
    assert "width" not in payload


# ------------------------------------------------------------------ media key no session took (#95)


async def test_media_key_without_a_session_goes_over_adb_where_it_can() -> None:
    """The SHIELD: /state reports a session, but the app says none took the key."""
    coordinator = _coordinator({"media": SESSION}, ADB)
    coordinator.client.key = AsyncMock(
        return_value={"ok": True, "via": "media_key", "session": False}
    )
    adb = AsyncMock()
    with patch("custom_components.pipup.coordinator.async_adb_key", adb):
        answer = await coordinator.async_send_key("pause")
    coordinator.client.key.assert_awaited_once_with("pause")
    adb.assert_awaited_once()
    assert adb.await_args.args[3] == "KEYCODE_MEDIA_PAUSE"
    assert answer["via"] == "adb"


async def test_media_key_without_a_session_and_without_adb_warns(caplog) -> None:
    coordinator = _coordinator({"media": SESSION}, {})
    sent = {"ok": True, "via": "media_key", "session": False}
    coordinator.client.key = AsyncMock(return_value=sent)
    with caplog.at_level(logging.WARNING):
        answer = await coordinator.async_send_key("pause")
    assert answer == sent
    assert "no media session took it" in caplog.text


async def test_media_key_a_session_took_stays_with_the_app() -> None:
    coordinator = _coordinator({"media": SESSION}, ADB)
    coordinator.client.key = AsyncMock(
        return_value={"ok": True, "via": "session", "session": True}
    )
    adb = AsyncMock()
    with patch("custom_components.pipup.coordinator.async_adb_key", adb):
        answer = await coordinator.async_send_key("pause")
    adb.assert_not_awaited()
    assert answer["via"] == "session"


# ------------------------------------------------------------------ screensaver (#95)


def test_screensaver_is_a_known_key() -> None:
    assert SEND_KEY_SCHEMA({"key": "screensaver"})["key"] == "screensaver"


async def test_screensaver_over_adb_is_one_fixed_command(hass: HomeAssistant) -> None:
    device = MagicMock()
    device.connect = AsyncMock()
    device.shell = AsyncMock(return_value="Starting: Intent { cmp=com.android.systemui/.Somnambulator }")
    device.close = AsyncMock()
    with patch("custom_components.pipup.adb.PiPupAdb", return_value=device):
        out = await async_adb_screensaver(hass, "192.168.1.21", ADB)
    await async_close_key_connection(hass, "192.168.1.21")
    device.shell.assert_awaited_once_with(ADB_SCREENSAVER, timeout=KEY_SHELL_TIMEOUT)
    assert ADB_SCREENSAVER == "am start -n com.android.systemui/.Somnambulator"
    assert out.startswith("Starting")


async def test_screensaver_key_goes_over_adb() -> None:
    coordinator = _coordinator({}, ADB)
    start = AsyncMock(return_value="Starting: Intent { cmp=com.android.systemui/.Somnambulator }")
    with patch("custom_components.pipup.coordinator.async_adb_screensaver", start):
        answer = await coordinator.async_send_key("screensaver")
    start.assert_awaited_once()
    coordinator.client.key.assert_not_awaited()
    assert answer["via"] == "adb"


async def test_screensaver_that_does_not_exist_says_so() -> None:
    coordinator = _coordinator({}, ADB)
    start = AsyncMock(return_value="Error: Activity class {com.android.systemui/...} does not exist.")
    with patch("custom_components.pipup.coordinator.async_adb_screensaver", start):
        with pytest.raises(PiPupError, match="did not start its screensaver"):
            await coordinator.async_send_key("screensaver")


async def test_screensaver_without_adb_says_so() -> None:
    coordinator = _coordinator({}, {})
    with pytest.raises(PiPupError, match="screensaver needs ADB"):
        await coordinator.async_send_key("screensaver")
