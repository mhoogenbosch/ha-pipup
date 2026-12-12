"""2.2.0 (PiPup #106): up to six buttons, buttons that keep the popup open, and their token."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.pipup.const import (
    BUTTON_TOKEN_TTL,
    DATA_BUTTON_TOKENS,
    DOMAIN,
    KEEP_OPEN_TOKEN_MAX,
)
from custom_components.pipup.services import SHOW_SCHEMA

BASE = "http://192.168.1.2:8123"
STATE = {
    "app": "PiPup",
    "version": "1.2.0",
    "id": "dev1",
    "name": "Garden",
    "visible": False,
    "popup": None,
    "popups": [],
    "push": {"supported": True, "webhook": True},
}
GARDEN = [
    {"id": "lights", "label": "Garden lights"},
    {"id": "garage", "label": "Garage door"},
    {"id": "close", "label": "Close", "keep_open": False},
]


def _six(n: int = 6) -> list[dict]:
    return [{"id": f"b{i}", "label": f"B{i}"} for i in range(n)]


def test_schema_takes_six_buttons_not_seven() -> None:
    SHOW_SCHEMA({"buttons": _six(6)})
    with pytest.raises(vol.Invalid):
        SHOW_SCHEMA({"buttons": _six(7)})


def test_schema_takes_keep_open_on_the_popup_and_a_button() -> None:
    data = SHOW_SCHEMA({"buttons_keep_open": True, "buttons": GARDEN})
    assert data["buttons_keep_open"] is True
    assert data["buttons"][2]["keep_open"] is False


class _Tv:
    """One set-up TV with push, plus the HTTP client and the push webhook path."""

    def __init__(self, hass, client, notify, push_path) -> None:
        self.hass, self.client, self.notify, self.push_path = hass, client, notify, push_path

    async def show(self, **data) -> str:
        """Show a popup; the callback path of its buttons."""
        await self.hass.services.async_call(DOMAIN, "show", data, blocking=True)
        return self.notify.await_args.args[0]["callback"].removeprefix(BASE)

    @property
    def payload(self) -> dict:
        return self.notify.await_args.args[0]

    async def press(self, path: str, button: str) -> None:
        await self.client.post(path, json={"popup": "garden", "button": button})
        await self.hass.async_block_till_done()


@pytest.fixture
async def tv(hass: HomeAssistant, hass_client_no_auth):
    await hass.config.async_update(internal_url=BASE)
    entry = MockConfigEntry(
        domain=DOMAIN, title="TV", unique_id="dev1",
        data={"host": "192.168.1.14", "port": 7979}, options={"update_source": "off"},
    )
    entry.add_to_hass(hass)
    notify = AsyncMock(return_value=None)
    settings = AsyncMock(return_value={})
    with patch.multiple(
        "custom_components.pipup.api.PiPupClient",
        state=AsyncMock(return_value=dict(STATE)),
        settings=settings,
        notify=notify,
    ), patch("custom_components.pipup.services.async_extract_config_entry_ids",
             AsyncMock(return_value={entry.entry_id})):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        push_url = next(c.kwargs["webhook"] for c in settings.call_args_list if "webhook" in c.kwargs)
        yield _Tv(hass, await hass_client_no_auth(), notify, push_url.removeprefix(BASE))


async def test_payload_carries_keep_open(hass: HomeAssistant, tv) -> None:
    await tv.show(popup_id="garden", title="Garden", buttons_keep_open=True, buttons=GARDEN)
    assert tv.payload["buttonsKeepOpen"] is True
    assert tv.payload["buttons"] == [
        {"id": "lights", "label": "Garden lights"},
        {"id": "garage", "label": "Garage door"},
        {"id": "close", "label": "Close", "keepOpen": False},
    ]


async def test_classic_payload_is_unchanged(hass: HomeAssistant, tv) -> None:
    await tv.show(popup_id="garden", title="Garden", buttons=[{"id": "x", "label": "X"}])
    assert "buttonsKeepOpen" not in tv.payload
    assert tv.payload["buttons"] == [{"id": "x", "label": "X"}]


async def test_keep_open_buttons_fire_every_press_until_a_closing_one(hass: HomeAssistant, tv) -> None:
    path = await tv.show(popup_id="garden", title="Garden", buttons_keep_open=True, buttons=GARDEN)
    events = async_capture_events(hass, "pipup_button")
    await tv.press(path, "lights")
    await tv.press(path, "garage")
    await tv.press(path, "lights")
    assert [e.data["button"] for e in events] == ["lights", "garage", "lights"]
    # "close" (keep_open: false) closes the popup on the TV and uses the token up
    await tv.press(path, "close")
    await tv.press(path, "lights")
    assert [e.data["button"] for e in events] == ["lights", "garage", "lights", "close"]


async def test_a_single_keep_open_button_on_a_classic_popup(hass: HomeAssistant, tv) -> None:
    buttons = [{"id": "lights", "label": "Lights", "keep_open": True}, {"id": "ok", "label": "OK"}]
    path = await tv.show(popup_id="garden", title="Garden", buttons=buttons)
    events = async_capture_events(hass, "pipup_button")
    await tv.press(path, "lights")
    await tv.press(path, "ok")
    await tv.press(path, "lights")
    assert [e.data["button"] for e in events] == ["lights", "ok"]


async def test_a_foreign_button_uses_a_keep_open_token_up(hass: HomeAssistant, tv) -> None:
    path = await tv.show(popup_id="garden", title="Garden", buttons_keep_open=True, buttons=GARDEN)
    events = async_capture_events(hass, "pipup_button")
    await tv.press(path, "unlock_front_door")
    await tv.press(path, "lights")
    assert events == []


async def test_popup_removed_push_ends_the_token(hass: HomeAssistant, tv) -> None:
    path = await tv.show(popup_id="garden", title="Garden", buttons_keep_open=True, buttons=GARDEN)
    events = async_capture_events(hass, "pipup_button")
    await tv.client.post(tv.push_path, json={
        **STATE, "event": "popup_removed", "reason": "expired", "removedId": "garden",
    })
    await hass.async_block_till_done()
    await tv.press(path, "lights")
    assert events == []


async def test_showing_the_same_popup_again_replaces_its_token(hass: HomeAssistant, tv) -> None:
    first = await tv.show(popup_id="garden", title="Garden", buttons_keep_open=True, buttons=GARDEN)
    second = await tv.show(popup_id="garden", title="Garden 2", buttons_keep_open=True, buttons=GARDEN)
    assert first != second
    events = async_capture_events(hass, "pipup_button")
    await tv.press(first, "lights")
    await tv.press(second, "lights")
    assert len(events) == 1


def _expiry(hass: HomeAssistant, path: str) -> timedelta:
    token = path.split("token=")[1]
    return hass.data[DOMAIN][DATA_BUTTON_TOKENS][token]["expires"] - dt_util.utcnow()


async def test_token_lifetime_follows_the_keep_open_popup(hass: HomeAssistant, tv) -> None:
    long = await tv.show(popup_id="a", title="A", duration=3600, buttons_keep_open=True, buttons=GARDEN)
    assert timedelta(minutes=60) < _expiry(hass, long) <= timedelta(minutes=61)
    short = await tv.show(popup_id="b", title="B", duration=30, buttons_keep_open=True, buttons=GARDEN)
    assert BUTTON_TOKEN_TTL - timedelta(seconds=5) < _expiry(hass, short) <= BUTTON_TOKEN_TTL
    forever = await tv.show(popup_id="c", title="C", duration=0, buttons_keep_open=True, buttons=GARDEN)
    assert KEEP_OPEN_TOKEN_MAX - timedelta(seconds=5) < _expiry(hass, forever) <= KEEP_OPEN_TOKEN_MAX
    classic = await tv.show(popup_id="d", title="D", duration=3600, buttons=[{"id": "x", "label": "X"}])
    assert _expiry(hass, classic) <= BUTTON_TOKEN_TTL
