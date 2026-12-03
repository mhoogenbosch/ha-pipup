"""2.1.0b5 (PiPup #95): the Watch Next tile on the media player, and READ_TV_LISTINGS over ADB."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from homeassistant.core import HomeAssistant

from custom_components.pipup.adb import AdbError, adb_ready

from .test_adb import _adb_session, _fake_device
from .test_media_click import PLEX, SESSION, TV, _player

TILE = {
    "package": PLEX, "title": "Slow Horses", "episodeTitle": "Hello Goodbye",
    "season": "4", "episode": "2", "positionMs": 1325000, "durationMs": 2830000,
    "type": "continue", "engagedAt": "2026-12-03T19:40:12Z", "artKey": "5a1c0e3f",
}
NO_SESSION = {"access": True, "package": None, "reason": "no_session_in_front", "watchNext": TILE}


def test_the_tile_fills_the_player_when_no_session_plays() -> None:
    player = _player({**TV, "media": NO_SESSION})
    assert player.media_title == "Hello Goodbye"
    assert player.media_series_title == "Slow Horses"
    assert player.media_season == "4"
    assert player.media_episode == "2"
    assert player.media_duration == 2830
    assert player.media_image_hash == "watchnext-5a1c0e3f"
    attrs = player.extra_state_attributes
    assert attrs["watch_next_type"] == "continue"
    assert attrs["watch_next_engaged_at"] == "2026-12-03T19:40:12Z"
    assert attrs["watch_next_saved_position"] == 1325


def test_a_movie_has_no_series() -> None:
    movie = {**TILE, "episodeTitle": None, "season": None, "episode": None, "title": "Heat"}
    player = _player({**TV, "media": {**NO_SESSION, "watchNext": movie}})
    assert player.media_title == "Heat"
    assert player.media_series_title is None


def test_a_playing_session_wins_over_the_tile() -> None:
    player = _player({**TV, "media": {**SESSION, "watchNext": TILE}})
    assert player.media_title == SESSION["title"]
    assert player.media_series_title is None
    assert "watch_next_type" not in player.extra_state_attributes


def test_no_tile_no_change() -> None:
    player = _player({**TV, "media": {"access": True, "package": None, "reason": "no_session"}})
    assert player.media_title is None
    assert player.media_image_hash is None


async def test_the_poster_comes_from_the_watch_next_route() -> None:
    player = _player({**TV, "media": NO_SESSION})
    player.coordinator.client.media_art = AsyncMock(return_value=(b"jpg", "image/jpeg"))
    assert await player.async_get_media_image() == (b"jpg", "image/jpeg")
    player.coordinator.client.media_art.assert_awaited_once_with(watch_next=True)


async def test_watch_next_is_a_runtime_permission(hass: HomeAssistant) -> None:
    device = _fake_device({})
    adb = await _adb_session(hass, device)
    await adb.set_watch_next(True)
    await adb.set_watch_next(False)
    assert device.calls == [
        "pm grant nl.rogro82.pipup android.permission.READ_TV_LISTINGS",
        "pm revoke nl.rogro82.pipup android.permission.READ_TV_LISTINGS",
    ]


async def test_an_app_too_old_for_watch_next_says_so(hass: HomeAssistant) -> None:
    device = _fake_device({
        "pm grant": "java.lang.SecurityException: Package nl.rogro82.pipup has not requested "
                    "permission android.permission.READ_TV_LISTINGS",
    })
    adb = await _adb_session(hass, device)
    with pytest.raises(AdbError) as err:
        await adb.set_watch_next(True)
    assert err.value.reason == "grant_failed"


def test_watch_next_counts_as_a_tested_adb_setup() -> None:
    assert adb_ready({"watch_next": True}, {})


def test_translations_have_watch_next() -> None:
    root = Path(__file__).parent.parent / "custom_components" / "pipup"
    for path in [root / "strings.json", *sorted((root / "translations").glob("*.json"))]:
        data = json.loads(path.read_text(encoding="utf-8"))
        section = data["options"]["step"]["init"]["sections"]["advanced_install"]
        assert "watch_next" in section["data"], path.name
        assert "watch_next" in section["data_description"], path.name
        assert "watch_next_needs_app" in data["options"]["error"], path.name
