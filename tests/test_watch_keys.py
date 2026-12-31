"""TV state push (PiPup #119): the list over ADB, one sensor per TV value, pushes update it."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.pipup.adb import AdbError, adb_ready
from custom_components.pipup.config_flow import WATCH_MAX, parse_watch_keys
from custom_components.pipup.const import DOMAIN
from custom_components.pipup.diagnostics import async_get_config_entry_diagnostics

from .test_adb import _adb_session, _fake_device, _section, _setup

INPUT = "prop:sys.tcl.inputid"
CHANNEL = "system:recent_play_channel_id"
STATE = {
    "app": "PiPup",
    "source": "mhoogenbosch/PiPup",
    "version": "1.7.0",
    "id": "dev1",
    "name": "Living Room",
    "visible": False,
    "popup": None,
    "popups": [],
    "push": {"supported": True, "webhook": True},
    "watch": {
        "keys": [INPUT, CHANNEL],
        "values": {INPUT: "HDMI1", CHANNEL: None},
        "errors": {CHANNEL: "SecurityException: not readable"},
    },
}
HA_URL = "http://192.168.1.2:8123"


def test_parse_watch_keys() -> None:
    """Same rules as the app: kinds in lower case, duplicates and blanks dropped."""
    assert parse_watch_keys(" PROP:a.b , system:c,,prop:a.b") == (["prop:a.b", "system:c"], [])
    assert parse_watch_keys("") == ([], [])
    assert parse_watch_keys("a.b,vendor:x,prop:,secure:a;b,global:ok") == (
        ["global:ok"], ["a.b", "vendor:x", "prop:", "secure:a;b"]
    )
    valid, invalid = parse_watch_keys(",".join(f"prop:p{i}" for i in range(WATCH_MAX + 1)))
    assert len(valid) == WATCH_MAX and invalid == [f"prop:p{WATCH_MAX}"]


async def test_the_list_goes_over_adb(hass: HomeAssistant) -> None:
    device = _fake_device(
        {"am broadcast": f'Broadcast completed: result=1, data="{INPUT},{CHANNEL}"'}
    )
    adb = await _adb_session(hass, device)
    await adb.set_watch_keys([INPUT, CHANNEL])
    command = next(c for c in device.calls if "SET_WATCH" in c)
    assert f'--es keys "{INPUT},{CHANNEL}"' in command


async def test_an_empty_list_is_sent_too(hass: HomeAssistant) -> None:
    device = _fake_device({"am broadcast": "Broadcast completed: result=1"})
    adb = await _adb_session(hass, device)
    await adb.set_watch_keys([])
    assert any('--es keys ""' in c for c in device.calls)


@pytest.mark.parametrize(
    "answer",
    [
        "Broadcast completed: result=0",  # an app without it
        'Broadcast completed: result=1, data="invalid"',  # the app refused an entry
    ],
)
async def test_a_refused_list_is_an_error(hass: HomeAssistant, answer: str) -> None:
    adb = await _adb_session(hass, _fake_device({"am broadcast": answer}))
    with pytest.raises(AdbError) as err:
        await adb.set_watch_keys([INPUT])
    assert err.value.reason == "grant_failed"


async def _start(hass: HomeAssistant, state: dict) -> tuple[MockConfigEntry, AsyncMock]:
    await hass.config.async_update(internal_url=HA_URL)
    entry = MockConfigEntry(
        domain=DOMAIN, title="TV", unique_id="dev1",
        data={"host": "192.168.1.14", "port": 7979}, options={"update_source": "off"},
    )
    entry.add_to_hass(hass)
    settings = AsyncMock(return_value={})
    with patch.multiple(
        "custom_components.pipup.api.PiPupClient",
        state=AsyncMock(return_value=state), settings=settings,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry, settings


async def _push(hass, hass_client_no_auth, settings: AsyncMock, body: dict) -> None:
    url = next(c.kwargs["webhook"] for c in settings.call_args_list if "webhook" in c.kwargs)
    client = await hass_client_no_auth()
    with patch.multiple(
        "custom_components.pipup.api.PiPupClient",
        state=AsyncMock(return_value={k: v for k, v in body.items() if k != "event"}),
        settings=settings,
    ):
        assert (await client.post(url.removeprefix(HA_URL), json=body)).status == 200
        await hass.async_block_till_done()


def _sensor(hass: HomeAssistant, key: str) -> str | None:
    return er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"dev1_watch_{key}")


async def test_sensors_and_push(hass: HomeAssistant, hass_client_no_auth) -> None:
    _, settings = await _start(hass, dict(STATE))
    # never over HTTP: the app has no login there
    assert not any("watch" in c.kwargs for c in settings.call_args_list)
    assert hass.states.get(_sensor(hass, INPUT)).state == "HDMI1"
    channel = hass.states.get(_sensor(hass, CHANNEL))
    assert channel.state == "unknown"
    assert channel.attributes["error"].startswith("SecurityException")

    events = async_capture_events(hass, "pipup_event")
    changed = {**STATE["watch"], "values": {INPUT: "TV", CHANNEL: None}}
    await _push(hass, hass_client_no_auth, settings,
                {**STATE, "watch": changed, "event": "watch", "key": INPUT, "old": "HDMI1", "new": "TV"})
    assert hass.states.get(_sensor(hass, INPUT)).state == "TV"
    data = events[0].data
    assert (data["event"], data["key"], data["old"], data["new"]) == ("watch", INPUT, "HDMI1", "TV")

    await _push(hass, hass_client_no_auth, settings, {**STATE, "watch": changed, "event": "screen_off"})
    assert "key" not in events[-1].data


async def test_another_list_rebuilds_the_sensors(hass: HomeAssistant, hass_client_no_auth) -> None:
    """Also when it was set by hand: the app's own list counts."""
    _, settings = await _start(hass, dict(STATE))
    other = {"keys": [INPUT, "global:x"], "values": {INPUT: "TV", "global:x": "1"}, "errors": None}
    await _push(hass, hass_client_no_auth, settings, {**STATE, "watch": other, "event": "settings"})
    assert hass.states.get(_sensor(hass, "global:x")).state == "1"
    assert hass.states.get(_sensor(hass, INPUT)).state == "TV"
    assert _sensor(hass, CHANNEL) is None


async def test_an_app_without_it_has_no_sensors(hass: HomeAssistant) -> None:
    await _start(hass, {k: v for k, v in STATE.items() if k != "watch"})
    assert _sensor(hass, INPUT) is None


async def _save(hass: HomeAssistant, entry, value: str) -> dict:
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        flow["flow_id"], _section(watch_keys=value)
    )


@pytest.fixture
def adb() -> MagicMock:
    """The ADB connection of the options form."""
    session = MagicMock(connect=AsyncMock(), set_watch_keys=AsyncMock())
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)
    with patch("custom_components.pipup.config_flow.PiPupAdb", return_value=session):
        yield session


async def test_saving_sends_only_a_changed_list(hass: HomeAssistant, adb: MagicMock) -> None:
    entry, patchers = await _setup(hass, dict(STATE))
    try:
        assert (await _save(hass, entry, f"{INPUT}, {CHANNEL}"))["type"] == "create_entry"
        adb.set_watch_keys.assert_awaited_once_with([INPUT, CHANNEL])
        assert entry.options["watch_keys"] == f"{INPUT},{CHANNEL}"

        await _save(hass, entry, f"{INPUT},{CHANNEL}")
        adb.set_watch_keys.assert_awaited_once()

        await _save(hass, entry, "")
        assert adb.set_watch_keys.await_args.args == ([],)
        assert entry.options["watch_keys"] == ""
    finally:
        for p in patchers:
            p.stop()


async def test_a_wrong_entry_is_not_saved(hass: HomeAssistant, adb: MagicMock) -> None:
    entry, patchers = await _setup(hass, dict(STATE))
    try:
        result = await _save(hass, entry, "sys.tcl.inputid")
        assert result["errors"] == {"advanced_install": "invalid_watch_keys"}
        adb.set_watch_keys.assert_not_awaited()
        assert "watch_keys" not in entry.options
    finally:
        for p in patchers:
            p.stop()


async def test_an_older_app_is_refused_with_a_reason(hass: HomeAssistant, adb: MagicMock) -> None:
    entry, patchers = await _setup(hass, {k: v for k, v in STATE.items() if k != "watch"})
    try:
        result = await _save(hass, entry, INPUT)
        assert result["errors"] == {"advanced_install": "watch_keys_needs_app"}
        adb.set_watch_keys.assert_not_awaited()
    finally:
        for p in patchers:
            p.stop()


async def test_an_app_that_gains_it_while_ha_runs(hass: HomeAssistant, hass_client_no_auth) -> None:
    """Update the app, then fill in the list: the sensors come without a manual reload."""
    old = {k: v for k, v in STATE.items() if k != "watch"}
    _, settings = await _start(hass, old)
    empty = {"keys": [], "values": {}, "errors": None}
    await _push(hass, hass_client_no_auth, settings, {**STATE, "watch": empty, "event": "started"})
    await _push(hass, hass_client_no_auth, settings, {**STATE, "event": "settings"})
    assert hass.states.get(_sensor(hass, INPUT)).state == "HDMI1"


async def test_a_stored_list_does_not_block_an_older_app(hass: HomeAssistant, adb: MagicMock) -> None:
    """After a downgrade of the app the other options save, and the list can be cleared."""
    old = {k: v for k, v in STATE.items() if k != "watch"}
    entry, patchers = await _setup(hass, old, {"watch_keys": INPUT})
    adb.set_media_access = AsyncMock()
    try:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            flow["flow_id"], _section(watch_keys=INPUT, media_access=True)
        )
        assert result["type"] == "create_entry"
        adb.set_media_access.assert_awaited_once_with(True)

        flow = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            flow["flow_id"], _section(watch_keys="", media_access=True)
        )
        assert result["type"] == "create_entry"
        assert entry.options["watch_keys"] == ""
        adb.set_watch_keys.assert_not_awaited()
    finally:
        for p in patchers:
            p.stop()


async def test_a_wrong_entry_stays_in_the_form(hass: HomeAssistant, adb: MagicMock) -> None:
    """Also when another field of the section is wrong too."""
    entry, patchers = await _setup(hass, dict(STATE))
    try:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            flow["flow_id"], _section(watch_keys=f"{INPUT},oops", click_packages="plex")
        )
        assert result["errors"] == {"advanced_install": "invalid_click_packages"}
        section = next(v for k, v in result["data_schema"].schema.items() if k == "advanced_install")
        field = next(k for k in section.schema.schema if k == "watch_keys")
        assert field.description["suggested_value"] == f"{INPUT},oops"
    finally:
        for p in patchers:
            p.stop()


async def test_diagnostics_leave_the_values_out(hass: HomeAssistant) -> None:
    entry, _ = await _start(hass, dict(STATE))
    entry.runtime_data.client.diagnose = AsyncMock(return_value=None)
    watch = (await async_get_config_entry_diagnostics(hass, entry))["state"]["watch"]
    assert watch["values"] == {INPUT: "**REDACTED**", CHANNEL: None}
    assert watch["keys"] == [INPUT, CHANNEL]
    assert entry.runtime_data.data["watch"]["values"][INPUT] == "HDMI1"


def test_a_list_means_adb_was_tested() -> None:
    assert adb_ready({"watch_keys": INPUT}, STATE)
    assert not adb_ready({"watch_keys": ""}, STATE)
