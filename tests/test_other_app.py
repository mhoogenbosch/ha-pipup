"""2.3.0b1: a repair when the app on the TV is another PiPup, and nothing on any doubt."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.pipup.api import PiPupClient, PiPupError, PiPupUnsupportedError
from custom_components.pipup.app_identity import APP_SOURCE, is_variant
from custom_components.pipup.const import DOMAIN
from custom_components.pipup.update import PiPupUpdateEntity
from homeassistant.helpers.aiohttp_client import async_get_clientsession

OURS = {"app": "PiPup", "version": "1.5.0", "id": "dev1", "name": "TV", "visible": False,
        "popups": [], "haPipup": {}, "update": {}}
VARIANT = {**OURS, "version": "0.17.6-beta.20261220.1627", "id": "other"}
STATE = "custom_components.pipup.api.PiPupClient.state"


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (None, False),
        ({}, False),
        ({"version": "0.17.6"}, False),  # our own old app: no haPipup block yet
        ({"version": "0.21.0", "haPipup": {}}, False),
        ({"version": "1.5.0", "haPipup": {}}, False),
        ({"version": "nightly", "haPipup": {}}, False),
        ({"version": "1.5.1-beta.1", "source": APP_SOURCE, "haPipup": {}}, False),
        ({"version": "9.9.9", "source": APP_SOURCE}, False),
        ({"version": "0.17.6-beta.20261220.1627", "haPipup": {}}, True),
        ({"version": "1.5.1", "haPipup": {}}, True),
        ({"version": "2.0.0", "source": "someone/else"}, True),
    ],
)
def test_is_variant(data, expected) -> None:
    assert is_variant(data) is expected


@pytest.mark.parametrize(
    ("kwargs", "unsupported"),
    [
        ({"status": 400, "text": "invalid request: unknown"}, True),
        ({"status": 404, "text": "Not Found"}, True),
        ({"status": 200, "text": "OK"}, True),
        ({"status": 200, "text": "[]"}, True),
        ({"status": 500, "text": "boom"}, False),
        ({"exc": TimeoutError()}, False),
    ],
)
async def test_state_tells_another_app_from_a_failure(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, kwargs, unsupported
) -> None:
    aioclient_mock.get("http://1.2.3.4:7979/state", **kwargs)
    client = PiPupClient(async_get_clientsession(hass), "1.2.3.4", 7979)
    with pytest.raises(PiPupError) as err:
        await client.state()
    assert isinstance(err.value, PiPupUnsupportedError) is unsupported


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="TV", unique_id="dev1",
        data={"host": "192.168.1.14", "port": 7979}, options={"update_source": "off"},
    )
    entry.add_to_hass(hass)
    return entry


def _issue(hass: HomeAssistant, entry: MockConfigEntry):
    return ir.async_get(hass).async_get_issue(DOMAIN, f"other_app_{entry.entry_id}")


async def test_replaced_after_setup(hass: HomeAssistant) -> None:
    """Two answers raise it, a TV that is off changes nothing, our app clears it."""
    entry = _entry(hass)
    with patch(STATE, AsyncMock(return_value=dict(OURS))) as state:
        assert await hass.config_entries.async_setup(entry.entry_id)
        coordinator = entry.runtime_data
        assert _issue(hass, entry) is None

        state.side_effect = PiPupUnsupportedError("x")
        await coordinator.async_refresh()
        assert _issue(hass, entry) is None
        await coordinator.async_refresh()
        issue = _issue(hass, entry)
        assert issue.translation_key == "other_app"
        assert issue.translation_placeholders == {"name": "TV", "host": "192.168.1.14"}

        state.side_effect = PiPupError("off")
        await coordinator.async_refresh()
        assert _issue(hass, entry) is not None

        state.side_effect = None
        await coordinator.async_refresh()
        assert _issue(hass, entry) is None


async def test_off_never_raises(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with patch(STATE, AsyncMock(return_value=dict(OURS))) as state:
        assert await hass.config_entries.async_setup(entry.entry_id)
        state.side_effect = PiPupError("off")
        for _ in range(4):
            await entry.runtime_data.async_refresh()
    assert _issue(hass, entry) is None


async def test_at_startup_counts_across_setup_retries(hass: HomeAssistant) -> None:
    """Home Assistant started with the other app: setup fails, a retry is a new coordinator."""
    entry = _entry(hass)
    with patch(STATE, AsyncMock(side_effect=PiPupUnsupportedError("x"))) as state:
        assert not await hass.config_entries.async_setup(entry.entry_id)
        assert _issue(hass, entry) is None
        await hass.config_entries.async_reload(entry.entry_id)
        assert _issue(hass, entry).translation_key == "other_app"

        state.side_effect = None
        state.return_value = dict(OURS)
        await hass.config_entries.async_reload(entry.entry_id)
        assert _issue(hass, entry) is None


async def test_variant_gets_the_mild_text_and_no_updates(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with patch(STATE, AsyncMock(return_value=dict(VARIANT))):
        assert await hass.config_entries.async_setup(entry.entry_id)
        coordinator = entry.runtime_data
        await coordinator.async_refresh()
        assert _issue(hass, entry).translation_key == "other_app_variant"
        assert coordinator.client.auto_update is False

        entity = PiPupUpdateEntity(coordinator, entry, "github:mhoogenbosch/PiPup")
        entity._latest = "1.5.0"
        assert entity.latest_version == entity.installed_version == VARIANT["version"]
        with pytest.raises(HomeAssistantError):
            await entity.async_install(None, False)
        coordinator.data = dict(OURS, version="1.4.0")
        assert entity.latest_version == "1.5.0"


async def test_ignored_repair_stays_ignored(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with patch(STATE, AsyncMock(return_value=dict(VARIANT))):
        assert await hass.config_entries.async_setup(entry.entry_id)
        coordinator = entry.runtime_data
        await coordinator.async_refresh()
        ir.async_ignore_issue(hass, DOMAIN, _issue(hass, entry).issue_id, True)
        await coordinator.async_refresh()
        assert _issue(hass, entry).dismissed_version is not None


async def test_removing_the_tv_removes_the_repair(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with patch(STATE, AsyncMock(return_value=dict(VARIANT))), patch(
        "custom_components.pipup.api.PiPupClient.settings", AsyncMock(return_value={})
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await entry.runtime_data.async_refresh()
        assert _issue(hass, entry) is not None
        await hass.config_entries.async_remove(entry.entry_id)
    assert _issue(hass, entry) is None


def test_texts_exist_in_every_language() -> None:
    root = Path(__file__).parent.parent / "custom_components" / "pipup"
    for name in ("strings.json", "translations/en.json", "translations/nl.json"):
        issues = json.loads((root / name).read_text(encoding="utf-8"))["issues"]
        for key in ("other_app", "other_app_variant"):
            assert "{name}" in issues[key]["title"] and "{host}" in issues[key]["description"]


def test_no_literal_line_breaks_in_texts() -> None:
    """PiPup #126: a repair showed "\\n\\n" as text."""
    root = Path(__file__).parent.parent / "custom_components" / "pipup"
    for name in ("strings.json", "translations/en.json", "translations/nl.json"):
        assert "\\\\n" not in (root / name).read_text(encoding="utf-8"), name


async def test_no_regrant_for_another_app(hass: HomeAssistant) -> None:
    """2.3.0b2: another PiPup app's permissions are not ours to set."""
    entry = _entry(hass)
    with patch(STATE, AsyncMock(return_value=dict(OURS))):
        assert await hass.config_entries.async_setup(entry.entry_id)
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "adb_regrant": True}
        )
        await hass.async_block_till_done()
        coordinator = entry.runtime_data
        with patch.object(coordinator, "_async_regrant", AsyncMock()) as regrant:
            coordinator._check_grants({**VARIANT, "permissions": {"overlay": False}})
            await hass.async_block_till_done()
            regrant.assert_not_called()
            coordinator._check_grants({**OURS, "permissions": {"overlay": False}})
            await hass.async_block_till_done()
            regrant.assert_called_once()
