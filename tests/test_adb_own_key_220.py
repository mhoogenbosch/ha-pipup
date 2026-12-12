"""2.2.0: ADB always signs with PiPup's own key; TVs on the Android TV key get a repair."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from adb_shell.exceptions import TcpTimeoutException
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pipup.const import DOMAIN, ISSUE_ADB_OWN_KEY
from custom_components.pipup.repairs import AdbOwnKeyRepairFlow, async_create_fix_flow

STATE = {"app": "PiPup", "version": "1.1.0", "id": "dev1", "name": "TV", "visible": False, "popup": None}
HOST = "192.168.1.14"


async def _setup(hass: HomeAssistant, options: dict) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="TV Milan", unique_id="dev1", version=1, minor_version=1,
        data={"host": HOST, "port": 7979}, options={"update_source": "off", **options},
    )
    entry.add_to_hass(hass)
    with patch.multiple(
        "custom_components.pipup.api.PiPupClient",
        state=AsyncMock(return_value=dict(STATE)),
        settings=AsyncMock(return_value={}),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def _issue(hass: HomeAssistant, entry: MockConfigEntry):
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE_ADB_OWN_KEY}_{entry.entry_id}")


async def test_android_tv_key_migrates_to_own_key_with_a_repair(hass: HomeAssistant) -> None:
    entry = await _setup(hass, {"install_method": "adb", "adb_port": 5555, "adb_key": "androidtv"})
    assert entry.minor_version == 2
    assert "adb_key" not in entry.options
    assert entry.options["install_method"] == "adb"
    issue = _issue(hass, entry)
    assert issue is not None and issue.is_fixable and issue.is_persistent
    assert issue.translation_placeholders == {"name": "TV Milan", "host": HOST}


@pytest.mark.parametrize("options", [{"adb_key": "own"}, {}])
async def test_own_key_or_no_key_migrates_quietly(hass: HomeAssistant, options: dict) -> None:
    entry = await _setup(hass, {"install_method": "adb", **options})
    assert entry.minor_version == 2
    assert "adb_key" not in entry.options
    assert _issue(hass, entry) is None


def _device(connect_side_effect=None) -> MagicMock:
    device = MagicMock()
    device.connect = AsyncMock(side_effect=connect_side_effect)
    device.close = AsyncMock()
    return device


async def _run_repair(hass: HomeAssistant, entry: MockConfigEntry, device: MagicMock):
    flow = await async_create_fix_flow(
        hass, f"{ISSUE_ADB_OWN_KEY}_{entry.entry_id}", {"entry_id": entry.entry_id}
    )
    assert isinstance(flow, AdbOwnKeyRepairFlow)
    flow.hass = hass
    form = await flow.async_step_init()
    assert form["type"] == "form" and form["step_id"] == "connect"
    assert form["description_placeholders"] == {"name": "TV Milan", "host": HOST}
    with (
        patch("custom_components.pipup.adb.AdbDeviceAsync", return_value=device),
        patch("custom_components.pipup.adb.async_get_signer", AsyncMock(return_value=object())),
    ):
        return await flow.async_step_connect({})


async def test_repair_connects_waits_and_clears_the_issue(hass: HomeAssistant) -> None:
    entry = await _setup(hass, {"install_method": "adb", "adb_key": "androidtv"})
    device = _device()
    result = await _run_repair(hass, entry, device)
    assert result["type"] == "create_entry"
    assert device.connect.await_args.kwargs["auth_timeout_s"] == 30.0
    assert _issue(hass, entry) is None


async def test_repair_not_answered_on_the_tv_asks_again(hass: HomeAssistant) -> None:
    entry = await _setup(hass, {"install_method": "adb", "adb_key": "androidtv"})

    async def unanswered(rsa_keys, auth_timeout_s, auth_callback):
        auth_callback(None)
        raise TcpTimeoutException("no answer")

    result = await _run_repair(hass, entry, _device(unanswered))
    assert result["type"] == "form" and result["errors"] == {"base": "not_authorized"}
    assert _issue(hass, entry) is not None


async def test_repair_tv_unreachable(hass: HomeAssistant) -> None:
    entry = await _setup(hass, {"install_method": "adb", "adb_key": "androidtv"})
    result = await _run_repair(hass, entry, _device(TcpTimeoutException("no answer")))
    assert result["type"] == "form" and result["errors"] == {"base": "cannot_connect"}
    assert _issue(hass, entry) is not None


async def test_any_adb_connection_with_the_own_key_clears_the_issue(hass: HomeAssistant) -> None:
    from custom_components.pipup.adb import PiPupAdb

    entry = await _setup(hass, {"install_method": "adb", "adb_key": "androidtv"})
    assert _issue(hass, entry) is not None
    with (
        patch("custom_components.pipup.adb.AdbDeviceAsync", return_value=_device()),
        patch("custom_components.pipup.adb.async_get_signer", AsyncMock(return_value=object())),
    ):
        async with PiPupAdb(hass, HOST, dict(entry.options)) as adb:
            await adb.connect(1)
    assert _issue(hass, entry) is None


def test_repair_texts_exist_in_every_language() -> None:
    import json
    from pathlib import Path

    root = Path(__file__).parent.parent / "custom_components" / "pipup"
    for path in [root / "strings.json", *sorted((root / "translations").glob("*.json"))]:
        data = json.loads(path.read_text(encoding="utf-8"))
        issue = data["issues"][ISSUE_ADB_OWN_KEY]
        assert {"cannot_connect", "not_authorized", "key_unreadable"} <= set(issue["fix_flow"]["error"])
        assert "adb_key" not in data.get("selector", {})
        assert "adb_no_androidtv_key" not in data["options"]["error"]
