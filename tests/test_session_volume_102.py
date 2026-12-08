"""PiPup #102: a leftover background session, and a volume level the TV drops.

1. A session that neither plays nor buffers counts only for the app in front. App 1.0.0
   reports Jellyfin's leftover session (stopped, no title) while LazyMedia plays in front
   without a session; app >= 1.1.0-beta.6 reports no package with no_session_in_front.
2. A box that hands the volume to the TV over HDMI-CEC drops a level: app >= 1.1.0-beta.6
   answers 409 and reports absolute false; app 1.0.0 answers ok with the volume unchanged.
"""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.pipup.api import PiPupVolumeIgnoredError
from custom_components.pipup.media_player import level_ignored

from .test_foreground_screen import (  # noqa: F401  (the fixture applies here too)
    SCREEN_ON,
    TV33,
    _entity_id,
    _no_restart_pause_and_an_app_list,
    _stop,
    _tv,
)

JELLYFIN = "org.jellyfin.androidtv"
LAZYMEDIA = "com.lazycatsoftware.lazymediadeluxe"
SPOTIFY = "com.spotify.tv.android"
LAUNCHER = "com.google.android.apps.tv.launcherx"
LAZY_FRONT = {"package": LAZYMEDIA, "label": "LazyMedia Deluxe", "since": "2026-12-08T09:00:00Z"}
# app 1.0.0: the first session Android lists, whatever its state (STATE_NONE -> stopped)
JELLYFIN_LEFTOVER = {"access": True, "package": JELLYFIN, "state": "stopped", "canSeek": True}
SHIELD = {
    **TV33, "version": "1.0.0",
    "volume": {"level": 100, "step": 15, "max": 15, "muted": False, "fixed": False},
}


# app >= 1.1.0-beta.6: the answer to a level the TV dropped (409)
IGNORED_409 = {
    "ok": False,
    "message": "the TV ignored the level: on this device the volume goes to the TV over "
               "HDMI-CEC; use step=up|down or mute",
    "level": 100, "step": 15, "max": 15, "muted": False, "fixed": False, "absolute": False,
    "error": "volume_ignored",
}


def _player(hass: HomeAssistant, entity_id: str):
    return hass.data["entity_components"]["media_player"].get_entity(entity_id)


async def _update(entry, hass: HomeAssistant, **changes) -> None:
    """New data from the TV, through the coordinator as a poll brings it."""
    coordinator = entry.runtime_data
    coordinator.async_set_updated_data({**coordinator.data, **changes})
    await hass.async_block_till_done()


# ------------------------------------------------------------------ 1. the session


@pytest.mark.parametrize(
    "media",
    [
        pytest.param(JELLYFIN_LEFTOVER, id="app-1.0.0"),
        pytest.param(
            {"access": True, "package": None, "reason": "no_session_in_front"}, id="app-1.1.0b6"
        ),
        # 1.1.0-beta.4/5: the reason, but still the leftover session's package
        pytest.param(
            {**JELLYFIN_LEFTOVER, "reason": "no_session_in_front"}, id="app-1.1.0b5"
        ),
    ],
)
async def test_a_leftover_background_session_does_not_name_the_app(
    hass: HomeAssistant, media: dict
) -> None:
    tv = {**TV33, "media": media, "foreground": LAZY_FRONT}
    with patch(
        "custom_components.pipup.api.PiPupClient.screen", AsyncMock(return_value=b"jpeg")
    ):
        entry, patchers = await _tv(hass, tv, dict(SCREEN_ON))
        try:
            entity_id = _entity_id(hass, "media_player")
            state = hass.states.get(entity_id)
            assert state.state == "on"
            assert state.attributes["app_id"] == LAZYMEDIA
            assert state.attributes["app_name"] == "LazyMedia Deluxe"
            assert state.attributes["source"] == "LazyMedia Deluxe"
            assert "media_title" not in state.attributes
            # the screen stands in for artwork
            assert _player(hass, entity_id).media_image_hash.startswith("screen-")
            assert "entity_picture" in state.attributes
        finally:
            _stop(patchers)


@pytest.mark.parametrize("playback", ["playing", "buffering"])
async def test_a_live_background_session_still_wins(hass: HomeAssistant, playback: str) -> None:
    media = {
        "access": True, "package": SPOTIFY, "state": playback, "title": "Song",
        "artist": "Band", "artKey": "a1",
    }
    entry, patchers = await _tv(hass, {**TV33, "media": media, "foreground": LAZY_FRONT})
    try:
        state = hass.states.get(_entity_id(hass, "media_player"))
        assert state.state == playback
        assert state.attributes["app_id"] == SPOTIFY
        assert state.attributes["media_title"] == "Song"
        # the source stays the app in front
        assert state.attributes["source"] == "LazyMedia Deluxe"
    finally:
        _stop(patchers)


async def test_the_session_of_the_app_in_front_counts_when_paused(hass: HomeAssistant) -> None:
    media = {**JELLYFIN_LEFTOVER, "state": "paused", "title": "Episode 3"}
    front = {"package": JELLYFIN, "label": "Jellyfin", "since": "2026-12-08T09:00:00Z"}
    entry, patchers = await _tv(hass, {**TV33, "media": media, "foreground": front})
    try:
        entity_id = _entity_id(hass, "media_player")
        state = hass.states.get(entity_id)
        assert state.state == "paused"
        assert state.attributes["app_id"] == JELLYFIN
        assert state.attributes["media_title"] == "Episode 3"

        # stopped, still in front: still its session (idle), not the bare app; app >=
        # 1.1.0-beta.6 says reason stopped, app 1.0.0 says nothing
        await _update(entry, hass, media={**JELLYFIN_LEFTOVER, "reason": "stopped"})
        assert hass.states.get(entity_id).state == "idle"
        assert hass.states.get(entity_id).attributes["app_id"] == JELLYFIN
        await _update(entry, hass, media={**JELLYFIN_LEFTOVER})
        assert hass.states.get(entity_id).state == "idle"
        # without usage access no app in front is known: the session counts as before
        await _update(entry, hass, foreground=None)
        assert hass.states.get(entity_id).state == "idle"
        assert hass.states.get(entity_id).attributes["app_id"] == JELLYFIN
    finally:
        _stop(patchers)


@pytest.mark.parametrize(
    "media",
    [
        pytest.param({"access": True, "package": SPOTIFY, "state": "paused", "title": "Song"},
                     id="app-1.0.0"),
        pytest.param({"access": True, "package": None, "reason": "no_session_in_front"},
                     id="app-1.1.0b6"),
    ],
)
async def test_a_paused_background_session_leaves_the_home_screen(
    hass: HomeAssistant, media: dict
) -> None:
    """The home screen in front, Spotify paused behind it: the TV is on the home screen."""
    front = {"package": LAUNCHER, "label": "Google TV", "since": "2026-12-08T09:00:00Z"}
    entry, patchers = await _tv(hass, {**TV33, "media": media, "foreground": front})
    try:
        state = hass.states.get(_entity_id(hass, "media_player"))
        assert state.state == "on"
        assert state.attributes["app_id"] == LAUNCHER
        assert "media_title" not in state.attributes
        # the media keys stay: the app sends them to the session (commandTarget)
        assert state.attributes["supported_features"] & MediaPlayerEntityFeature.PLAY
    finally:
        _stop(patchers)


async def test_watch_next_shows_over_a_leftover_session(hass: HomeAssistant) -> None:
    """The tile of the app in front, while another app's stopped session lingers."""
    plex = "com.plexapp.android"
    media = {
        **JELLYFIN_LEFTOVER, "reason": "no_session_in_front",
        "watchNext": {"title": "Show", "episodeTitle": "Pilot", "type": "tv_episode"},
    }
    front = {"package": plex, "label": "Plex", "since": "2026-12-08T09:00:00Z"}
    entry, patchers = await _tv(hass, {**TV33, "media": media, "foreground": front})
    try:
        state = hass.states.get(_entity_id(hass, "media_player"))
        assert state.attributes["app_id"] == plex
        assert state.attributes["media_title"] == "Pilot"
        assert state.attributes["watch_next_type"] == "tv_episode"
    finally:
        _stop(patchers)


# ------------------------------------------------------------------ 2. the volume


def test_level_ignored_reads_an_unchanged_step() -> None:
    old = {"ok": True, "level": 100, "step": 15, "max": 15}
    # 25 % of 15 steps is step 4: still at 15, so dropped
    assert level_ignored(15, 15, 0.25, old)
    # one step off: could be rounding, not told apart
    assert not level_ignored(15, 15, 0.95, old)
    # it moved
    assert not level_ignored(15, 15, 0.25, {**old, "step": 4, "level": 26})
    # an app that checks itself (>= 1.1.0-beta.6) answers 409 instead
    assert not level_ignored(15, 15, 0.25, {**old, "absolute": True})
    # nothing to compare with
    assert not level_ignored(None, 15, 0.25, old)
    assert not level_ignored(15, 15, 0.25, {"ok": True})
    assert not level_ignored(15, 0, 0.25, old)


async def test_a_409_drops_the_slider_until_the_app_says_a_level_takes(
    hass: HomeAssistant,
) -> None:
    tv = {**SHIELD, "version": "1.1.0-beta.6",
          "volume": {**SHIELD["volume"], "absolute": True}}
    volume = AsyncMock(side_effect=PiPupVolumeIgnoredError(IGNORED_409["message"]))
    with patch("custom_components.pipup.api.PiPupClient.volume", volume):
        entry, patchers = await _tv(hass, tv)
        try:
            entity_id = _entity_id(hass, "media_player")
            features = hass.states.get(entity_id).attributes["supported_features"]
            assert features & MediaPlayerEntityFeature.VOLUME_SET
            assert hass.states.get(entity_id).attributes["volume_level"] == 1.0

            with pytest.raises(HomeAssistantError, match="HDMI-CEC"):
                await hass.services.async_call(
                    "media_player", "volume_set",
                    {"entity_id": entity_id, "volume_level": 0.3}, blocking=True,
                )
            state = hass.states.get(entity_id)
            assert not state.attributes["supported_features"] & MediaPlayerEntityFeature.VOLUME_SET
            assert state.attributes["supported_features"] & MediaPlayerEntityFeature.VOLUME_STEP
            assert state.attributes["supported_features"] & MediaPlayerEntityFeature.VOLUME_MUTE
            assert "volume_level" not in state.attributes

            # a poll that still says true (read before the app knew): no slider back
            await _update(entry, hass, volume={**tv["volume"]})
            features = hass.states.get(entity_id).attributes["supported_features"]
            assert not features & MediaPlayerEntityFeature.VOLUME_SET
            # the app says false, then true again (a level took, or the app restarted): back
            await _update(entry, hass, volume={**tv["volume"], "absolute": False})
            assert "volume_level" not in hass.states.get(entity_id).attributes
            await _update(entry, hass, volume={**tv["volume"], "absolute": True})
            features = hass.states.get(entity_id).attributes["supported_features"]
            assert features & MediaPlayerEntityFeature.VOLUME_SET
        finally:
            _stop(patchers)


async def test_absolute_false_means_no_slider(hass: HomeAssistant) -> None:
    tv = {**SHIELD, "volume": {**SHIELD["volume"], "absolute": False}}
    entry, patchers = await _tv(hass, tv)
    try:
        entity_id = _entity_id(hass, "media_player")
        state = hass.states.get(entity_id)
        assert not state.attributes["supported_features"] & MediaPlayerEntityFeature.VOLUME_SET
        assert "volume_level" not in state.attributes
        assert state.attributes["is_volume_muted"] is False

        # a fixed volume: the app says false there too, and the level stays shown as before
        await _update(entry, hass, volume={**SHIELD["volume"], "fixed": True, "absolute": False})
        state = hass.states.get(entity_id)
        assert not state.attributes["supported_features"] & MediaPlayerEntityFeature.VOLUME_SET
        assert state.attributes["volume_level"] == 1.0
    finally:
        _stop(patchers)


async def test_app_100_ignored_level_drops_the_slider(hass: HomeAssistant) -> None:
    """App 1.0.0 answers ok with the volume as it is: still at full volume."""
    volume = AsyncMock(return_value={
        "ok": True, "message": "ok", "level": 100, "step": 15, "max": 15,
        "muted": False, "fixed": False,
    })
    with patch("custom_components.pipup.api.PiPupClient.volume", volume):
        entry, patchers = await _tv(hass, dict(SHIELD))
        try:
            entity_id = _entity_id(hass, "media_player")
            with pytest.raises(HomeAssistantError, match="ignored the volume level"):
                await hass.services.async_call(
                    "media_player", "volume_set",
                    {"entity_id": entity_id, "volume_level": 0.3}, blocking=True,
                )
            volume.assert_awaited_once()
            state = hass.states.get(entity_id)
            assert not state.attributes["supported_features"] & MediaPlayerEntityFeature.VOLUME_SET
            assert "volume_level" not in state.attributes
            # a poll from the same app (no absolute) does not bring it back
            await _update(entry, hass, volume={**SHIELD["volume"]})
            features = hass.states.get(entity_id).attributes["supported_features"]
            assert not features & MediaPlayerEntityFeature.VOLUME_SET

            # the app updated to 1.1.0-beta.6 and says a level takes (another TV): back
            await _update(entry, hass, volume={**SHIELD["volume"], "absolute": True})
            features = hass.states.get(entity_id).attributes["supported_features"]
            assert features & MediaPlayerEntityFeature.VOLUME_SET
            assert hass.states.get(entity_id).attributes["volume_level"] == 1.0
        finally:
            _stop(patchers)


async def test_app_100_level_that_takes_is_no_error(hass: HomeAssistant) -> None:
    volume = AsyncMock(return_value={
        "ok": True, "message": "ok", "level": 33, "step": 5, "max": 15,
        "muted": False, "fixed": False,
    })
    with patch("custom_components.pipup.api.PiPupClient.volume", volume):
        entry, patchers = await _tv(hass, dict(SHIELD))
        try:
            entity_id = _entity_id(hass, "media_player")
            await hass.services.async_call(
                "media_player", "volume_set",
                {"entity_id": entity_id, "volume_level": 0.3}, blocking=True,
            )
            volume.assert_awaited_once()
            features = hass.states.get(entity_id).attributes["supported_features"]
            assert features & MediaPlayerEntityFeature.VOLUME_SET
        finally:
            _stop(patchers)


async def test_the_client_maps_a_409_on_volume(hass: HomeAssistant, aioclient_mock) -> None:
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    from custom_components.pipup.api import PiPupClient, PiPupError

    client = PiPupClient(async_get_clientsession(hass), "192.168.1.21", 7979)
    aioclient_mock.post("http://192.168.1.21:7979/volume", status=409, json=IGNORED_409)
    with pytest.raises(PiPupVolumeIgnoredError, match="HDMI-CEC"):
        await client.volume(level=30)
    # a 409 elsewhere stays a plain error
    aioclient_mock.clear_requests()
    aioclient_mock.post("http://192.168.1.21:7979/launch", status=409, json={"message": "busy"})
    with pytest.raises(PiPupError) as err:
        await client.launch(package="x")
    assert not isinstance(err.value, PiPupVolumeIgnoredError)
