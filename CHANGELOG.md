# Changelog

All notable changes to this integration ([mhoogenbosch/ha-pipup](https://github.com/mhoogenbosch/ha-pipup))
are documented here. The format is loosely based on [Keep a Changelog](https://keepachangelog.com/).

Every version below has a [GitHub release](https://github.com/mhoogenbosch/ha-pipup/releases) with the
full story in English and Dutch. Features marked *(app ≥ x.y.z)* need a matching version of the
[PiPup app](https://github.com/mhoogenbosch/PiPup) on the TV.

## [Unreleased]
### Documentation
- README: how to trigger on an HDMI input with *The app in front* (#75, tested by @sedgett on a TCL with Fire TV).
- README: link to the volume-per-source blueprint by @sedgett (#75).

## [v2.3.0] — 2027-01-01 (lost permissions set back over ADB, popups that let touches through; with app 1.6.0)
The stable release of 2.3.0b1, 2.3.0b2 and 2.3.0b3 (below), with the same code. Goes with app 1.6.0. Nothing to
change in your automations; both additions by @davbebawy do nothing until you use them.
### Added
- **Lost permissions set back over ADB** (by @davbebawy, PiPup #126): option in Advanced install, off by default.
  Confirmed on two TCL TVs (Android 12 and 14) and a Fire TV Stick. See 2.3.0b2.
- **`touch` on `pipup.show`** and a **Takes touches** switch on every overlay *(app ≥ 1.6.0)*, by @davbebawy. See 2.3.0b2.
- **A repair when the TV runs another PiPup app**, and no app updates offered for it. See 2.3.0b1.
### Fixed
- **Permissions given over ADB could land in the wrong profile** (PiPup #126, found by @Nazze). See 2.3.0b1 and 2.3.0b2.
- The options of a TV read better on a phone. See 2.3.0b3.
### Documentation
- Troubleshooting: what to do when the TV never asks *Allow USB debugging?* (PiPup #119, found by @davbebawy).

## [v2.3.0b3] — 2026-12-31 (test release: options that read well on a phone)
A **prerelease**, on top of 2.3.0b2 (below).
### Fixed
- The options of a TV read better on a phone: long labels ran through the text in the field. The labels are short
  now, with the explanation below the field.

## [v2.3.0b2] — 2026-12-31 (test release: lost permissions set back over ADB, popups that let touches through)
A **prerelease**, on top of 2.3.0b1 (below). Both additions are by @davbebawy. Nothing changes until you use them.
### Added
- **`touch` on `pipup.show`** and a **Takes touches** switch on every overlay *(app ≥ 1.6.0-beta.1)*: `false` or
  off lets touches through to the app behind the popup, for tablets and panels; on Android 12+ the popup is then
  slightly see-through. Left as they are, nothing changes.
- **Lost permissions set back over ADB**: option in Advanced install (off by default). When the app reports a lost
  permission (overlay, install, TCL auto-start, or the accessibility service that was on), after a reinstall or a
  switch to a Google TV kids profile (PiPup #126), it is set back over ADB, at most once per 10 minutes and never
  during an app update. When they keep disappearing it stops and raises a repair. `last_regrant`
  in diagnostics.
### Fixed
- The repair and error texts about permissions showed a literal `\n\n` instead of a line break (PiPup #126, @Nazze).
- The accessibility write after an install over ADB is read back and repeated once: on a TCL the first one
  may not stick.
- Settings read and written over ADB, such as the accessibility services, are those of the main profile
  (`--user 0`). Without it, `settings` uses the profile on screen, as `appops` does (PiPup #126).

## [v2.3.0b1] — 2026-12-30 (test release: a repair for another PiPup app, permissions for the main profile)
A **prerelease**. Works with every app version 2.2.0 worked with; app 1.5.1-beta.1 makes the check certain.
### Added
- **A repair when the TV runs another PiPup app**: the original or another version of it, which share the name and
  the port. Before, a TV whose app was replaced only showed as not connected. A version that answers in our format
  gets a milder repair that can be ignored. See [Another PiPup app on the TV](README.md#another-pipup-app-on-the-tv).
### Changed
- No app updates are offered for such another version: Android refuses ours over an app with another signature.
- The error while adding a TV with another PiPup app now says so. It also comes for an app that answers "not found"
  or something else than PiPup's state, which used to be "cannot connect" or an unknown error.
### Fixed
- **Permissions given over ADB could land in the wrong profile** (PiPup #126, found by @Nazze): overlay, install,
  TCL auto-start and usage access are now set with `--user 0`. Without it, `appops` uses the profile on screen, for
  instance a Google TV kids profile.
### Docs
- README: a *Built on ha-pipup* list, starting with [Easy Alerts TV](https://github.com/Ltek/easy-alerts-tv)
  by @Ltek (#73).
- README: how to follow the app in front without polling, and the events that were missing from the
  `pipup_event` list, such as `foreground` and `media` (#75).
- README: a new layout, with a quick start, contents, and tables for the options per TV, the entities, every
  `pipup.show` field, the other actions and both events. *Advanced install* and *Automatic updates* moved from
  *Known limitations* to *Configuration*. Old links keep working.
- README: PiPup is in the Marketplace catalog now (HACS before Home Assistant 2026.11): search for it, no link needed.
- README fixes: the TCL keep-alive example used `binary_sensor.…_reachable` (it is `…_connectivity`) and the
  `install.sh` example `update.…_app` (it is `…_pipup_app`), so a copy of them never ran; the bedtime example did
  nothing on a TV with media session access; `device_id` in `pipup_button` is the app's own id, not Home
  Assistant's; removing a TV also removes its options and overlays.

## [v2.2.0] — 2026-12-12 (buttons that keep the popup open, up to six buttons, ADB with PiPup's own key; with app 1.2.0)
The stable release of 2.2.0b1 and 2.2.0b2 (below). Goes with app 1.2.0, which ha-pipup offers as an update
on each TV. The buttons were asked for and tested by @adamkosmider (PiPup #106); the ADB change comes from
the HACS review.

> [!IMPORTANT]
> ### ⚠️ Breaking change: ADB always uses PiPup's own key
> The **ADB key** choice under *Advanced install* is gone: ha-pipup no longer reads the Android TV
> integration's key and always signs with its own (`.storage/pipup_adbkey`). **What you have to do:** a TV
> that used the Android TV key gets a repair, *allow PiPup's own ADB key once*. Stand at that TV, press
> Submit and accept *Allow USB debugging?* with **Always allow** + OK. Until then only the ADB features fail
> on that TV; popups keep working. Other TVs need nothing. See [Upgrading to 2.2.0](README.md#upgrading-to-220).

### Added
- **`buttons_keep_open`** and a per-button **`keep_open`** *(app ≥ 1.2.0)*: the popup with its live feed
  stays on screen after a press. The pressed button turns green for half a second *(app ≥ 1.2.0)*.
- **Up to six buttons**, on several rows *(app ≥ 1.2.0)*.
- **Repair "allow PiPup's own ADB key once"** for every TV that used the Android TV integration's key.
### Changed
- **ADB always signs with PiPup's own key**; the `adb_key` option is removed by a config entry migration.
- **The button token of a keep-open popup takes several presses** and lives as long as the popup.
### Docs
- Upgrading to 2.2.0: what to do when the TV shows no prompt (an earlier unanswered one can still be
  pending; restart the TV).

## [v2.2.0b2] — 2026-12-12 (test release: ADB always with PiPup's own key — breaking)
A **prerelease**. Goes with app 1.2.0-beta.1.

> [!IMPORTANT]
> ### ⚠️ Breaking change: ADB always uses PiPup's own key
> The **ADB key** choice under *Advanced install* is gone. Until 2.1.x a TV could use the Android TV
> integration's key (`.storage/androidtv_adbkey`); a custom integration should not read another
> integration's credentials (HACS review), so ha-pipup now always signs with its own key
> (`.storage/pipup_adbkey`). **What you have to do:** a TV that used the Android TV key is switched over
> by itself and gets a repair, *allow PiPup's own ADB key once*. Stand at that TV, press Submit in the
> repair and accept *Allow USB debugging?* with **Always allow** + OK. Until then only the ADB features
> fail on that TV (app updates over ADB, keys over ADB, the grants); popups keep working. A TV that
> already used PiPup's own key, or no ADB at all, needs nothing. See
> [Upgrading to 2.2.0](README.md#upgrading-to-220).

### Changed
- **ADB always signs with PiPup's own key.** The `adb_key` option, the error *the Android TV
  integration's ADB key does not exist* and every read of `.storage/androidtv_adbkey` are removed. The
  config entry moves to version 1.2; the migration drops the option.
### Added
- **Repair "allow PiPup's own ADB key once"**, for every TV that used the Android TV integration's key.
  *Submit* connects with PiPup's own key and waits 30 s for the TV's answer, so the prompt appears while
  you stand at the TV. It disappears when that works, or by itself after any successful ADB action with
  the new key.

## [v2.2.0b1] — 2026-12-12 (test release: buttons that keep the popup open, up to six buttons)
A **prerelease**. Goes with app 1.2.0-beta.1. Asked for by @adamkosmider (PiPup #106).
### Added
- **`buttons_keep_open`** *(app ≥ 1.2.0)*: a button press fires `pipup_button` and the popup, with its
  live feed, stays on screen, so one camera popup can switch the garden lights and open the garage door
  while you keep watching. A button's own `keep_open` wins, so a "Close" button with `keep_open: false`
  still closes it. BACK and `duration` close it as before. An older app closes the popup on a press.
- **Up to six buttons** (was three). The app puts more than three on several rows *(app ≥ 1.2.0)*.
### Changed
- **The button token of a keep-open popup takes several presses.** A press of a keep-open button leaves
  it valid; any other press uses it up, as before. It lives as long as the popup (its `duration` plus a
  minute, at least 15 minutes, at most 24 hours for an indefinite popup) and ends when the app reports
  the popup gone or when a popup with the same id on the same TV replaces it.

## [v2.1.0] — 2026-12-10 (the remote's other buttons, Watch Next, popup width, a clock that ticks; with app 1.1.0)
The stable release of everything tested in 2.1.0b1 to 2.1.0b7 (below). Goes with app 1.1.0, which ha-pipup
offers as an update on each TV. Most of it was asked for by @Ltek (PiPup #95), with reports from @vMoff
(PiPup #101) and @4hot (PiPup #102). Nothing to change in your automations: everything new is optional.
### Added
- **`pipup.send_key` takes the remote's other buttons**: the D-pad and OK, `menu`, `power`, `sleep`,
  `wakeup`, volume, channel, `info`, `guide`, `settings`, `close_dialogs`, `screensaver` and any Android
  `KEYCODE_*`. A key goes through the app where it can *(app ≥ 1.1.0)*, otherwise over ADB on a TV with a
  tested ADB setup, and otherwise the action fails with a hint.
- **`wakeup`**: screen on and screensaver ended without pressing anything; a wake over ADB that left the
  screen dark is tried once more.
- **Turn off with the sleep key over ADB** (*Advanced install*), instead of the device-admin lock that on a
  TCL is a deep sleep only the physical remote wakes from.
- **More about what is playing**: `media_subtitle`, `media_description`, `media_album_artist`,
  `media_disc_number`, `media_track_number`, and `media_reason` when nothing plays (`no_session`,
  `no_session_in_front`, `stopped`).
- **Watch Next** under *Advanced install* (PiPup #95): for an app without a media session (Plex on a TCL or a
  SHIELD) the media player shows the tile from the launcher's *Continue watching* row: title, series,
  season, episode, duration and poster. Not a live player state.
- **`popup_width` on `pipup.show`** (PiPup #101) and a per-TV *Default popup width*.
- **`clock` on `pipup.show`**: `{clock}` in `title` or `message` shows a running time that the TV advances
  every second between updates (`seconds`, `running`, optional `max_ahead`). It stops by itself when Home
  Assistant stops sending.
- **Icons for every entity and action** (`icons.json`).
### Changed
- **Keys over ADB share one connection per TV**, open for 5 minutes after the last key (was a new connection
  per key, 1–5 s each on a TCL); a key waits at most 10 s for an answer.
- **A media key no session took is no longer a quiet success**: ha-pipup presses it over ADB where it can,
  and `media_seek` / `pipup.seek` fail when no session plays instead of seeking another app's session.
- **`iot_class` is `local_push`** (was `local_polling`): the app pushes its state to a webhook.
### Fixed
- **A leftover session of an app in the background no longer names the app** (PiPup #102).
- **No volume slider where the TV drops a level** (PiPup #102, a SHIELD over HDMI-CEC); volume up/down and
  mute stay.


## [v2.1.0b7] — 2026-12-10 (test release: a clock that ticks on the TV)
Pre-release for testing *(app 1.1.0-beta.8)*; HACS only offers it with *Show beta versions* on.
### Added
- **`clock` on `pipup.show`** *(app ≥ 1.1.0)*: `{clock}` in `title` or `message` shows a running time
  that the TV advances every second between updates (`seconds`, `running`, optional `max_ahead`
  0–60). `running` is required, so the automation always says whether the clock counts; the TV never
  counts more than `max_ahead` (default 6) seconds past the last update, so the clock stops by itself
  when Home Assistant stops sending. An older app shows `{clock}` as written.

## [v2.1.0b6] — 2026-12-08 (test release: no stale session of a background app, no slider where the TV drops a level, icons)
Pre-release for testing *(app 1.1.0-beta.6; the two fixes also work with app 1.0.0)*; HACS only offers it with
*Show beta versions* on. Reported by @4hot (PiPup #102).
### Added
- **Icons for every entity and action** (`icons.json`): the screen and the popup sensor change with their
  state (a TV, crossed out when the screen is off; a message with a badge while a popup shows), and the
  actions in the action picker have their own icon. The connectivity and permission sensors keep their
  device class's icon. The three icons that were set in code moved to `icons.json`.
### Fixed
- **A leftover session of an app in the background no longer names the app** ([PiPup #102](https://github.com/mhoogenbosch/PiPup/issues/102)):
  a session that neither plays nor buffers counts only for the app in front. With Jellyfin stopped in the
  background and LazyMedia in front, the media player showed Jellyfin. It now shows the app in front, its name
  and the screenshot. A session that plays or buffers still wins from the background. Works with app 1.0.0 too.
- **No volume slider where the TV drops a level** ([PiPup #102](https://github.com/mhoogenbosch/PiPup/issues/102)):
  a box that hands the volume to the TV over HDMI-CEC (an NVIDIA SHIELD) plays at full volume and ignores a
  level without an error. A volume set there now fails with an error, and the slider goes; volume up/down and
  mute stay. The app says so *(app ≥ 1.1.0-beta.6)*; with app 1.0.0 ha-pipup sees it from the unchanged
  volume. The slider returns when the app reports that a level takes.

## [v2.1.0b5] — 2026-12-03 (test release: Watch Next for apps without a media session, PiPup #95)
Pre-release for testing *(app 1.1.0-beta.5)*; HACS only offers it with *Show beta versions* on. Asked for
by @Ltek.
### Added
- **Watch Next (TV listings)** under *Advanced install*: grants `READ_TV_LISTINGS` over ADB. When the app
  in front has no media session (Plex on a TCL and a SHIELD), the media player shows the tile that app put
  on the launcher's *Continue watching / Up next* row: `media_title` (the episode, or the title),
  `media_series_title`, `media_season`, `media_episode`, the duration and the poster. Attributes
  `watch_next_type`, `watch_next_engaged_at` and `watch_next_saved_position` say what it is and how old.
  Not a live player state. Needs *The app in front* as well, and app 1.1.0-beta.5.

## [v2.1.0b4] — 2026-12-02 (test release: why nothing plays, a key connection that stays open longer)
Pre-release for testing *(app 1.1.0-beta.4)*; HACS only offers it with *Show beta versions* on. After
@Ltek's test of 2.1.0b3 on a TCL Google TV (PiPup #95).
### Added
- **Attribute `media_reason` on the media player** *(app ≥ 1.1.0-beta.4)*: why nothing plays.
  `no_session` (no app has a session), `no_session_in_front` (the app on screen has none, as Plex on a
  TCL and a SHIELD) or `stopped`. Absent while something plays or is paused.
### Changed
- **The ADB connection for keys stays open 5 minutes after the last key** (was 30 s). The first press
  after a pause still took 3–6 s on the TCL while the connection opened. One the TV dropped in the
  meantime is still replaced within the same call.
- **`iot_class` is `local_push`** (was `local_polling`), as @Ltek pointed out: since app 0.24.0 the app
  pushes its state to a webhook, and ha-pipup stops polling once that webhook is set.

## [v2.1.0b3] — 2026-11-30 (test release: popup width, honest media keys, the screensaver)
Pre-release for testing *(app 1.1.0-beta.3)*; HACS only offers it with *Show beta versions* on.
### Added
- **`popup_width` on `pipup.show`** (PiPup #101, asked by @vMoff) and a per-TV *Default popup width*:
  a fixed width in px, the text wraps and the height follows. `0` in a call leaves the width to the
  content. Needs app 1.1.0-beta.3; older apps ignore it.
- **`screensaver` for `pipup.send_key`** (PiPup #95, @Ltek): starts the screensaver over ADB
  (`am start -n com.android.systemui/.Somnambulator`, tested by @Ltek on a TCL and a SHIELD). A TV
  without that screen gives an error.
### Changed
- **A media key no session took is no longer a quiet success** (PiPup #95). App 1.1.0-beta.3 answers
  `session: false` when it could only send a media key event. ha-pipup then presses the key over ADB on a
  TV with a tested ADB setup, and logs a warning otherwise. With that app, `media_seek` and `pipup.seek`
  fail when no session plays, instead of seeking another app's stopped session (Plex on a SHIELD).

## [v2.1.0b2] — 2026-11-27 (test release for PiPup #95: quicker keys over ADB, a second wake)
Pre-release for testing *(app 1.1.0-beta.2)*; HACS only offers it with *Show beta versions* on. After
@Ltek's test of 2.1.0b1 on a TCL Google TV (Android 14, #66).
### Changed
- **Keys over ADB share one connection per TV.** Every key over ADB (D-pad and OK below Android 13,
  `menu`, any `KEYCODE_*`, the media keys without a session, `close_dialogs`, the wake key) opened a new
  ADB connection: TCP plus the RSA handshake, 1–5 s per key on the TCL. The connection now stays open for
  30 s after the last key; keys to the same TV take turns on it. One the TV dropped in the meantime is
  replaced once, within the same call. Unloading the integration closes it. Installing keeps its own
  connection.
- A key over ADB waits at most 10 s for an answer instead of two minutes, so a connection a sleeping TV
  dropped without a word cannot hold an action that long.
### Fixed
- **A wake over ADB that left the screen dark is tried once more.** After `KEYCODE_WAKEUP` (from
  `wakeup`, the media player's on, the Screen switch or `pipup.launch_app`), ha-pipup asks the app after
  2 s whether the screen is on, and sends the key once more when it is not, or when the app cannot tell
  yet. Once the TCL did not wake within 30 s, and the next try worked. The answer has
  `adb_wake_attempts`.

## [v2.1.0b1] — 2026-11-25 (test release for PiPup #95: the remote's other buttons, wake, sleep over ADB)
Pre-release for testing *(app 1.1.0-beta.1)*; HACS only offers it with *Show beta versions* on. Asked for by
@Ltek (PiPup #95), to control a TV with PiPup alone.
### Added
- **`pipup.send_key` takes the remote's other buttons**: `up`, `down`, `left`, `right`, `ok` (also `center`,
  `select`), `menu`, `power`, `sleep`, `wakeup`, `volume_up`, `volume_down`, `mute`, `channel_up`,
  `channel_down`, `info`, `guide`, `settings`, `close_dialogs`, and any Android key name (`KEYCODE_*`,
  exactly capitals, digits and underscores). A key the app lists in `/state.control.keys` goes through the
  app (D-pad/OK on Android 13+ with app ≥ 1.1.0, home/back with its accessibility service); volume goes
  through the app's volume control; everything else goes over ADB on a TV with a tested ADB setup, and
  otherwise the action fails with a hint. Home and back now also go over ADB when the app cannot.
- **`wakeup`**: the screen on and the screensaver ended, without pressing anything, and nothing at all when
  the screen is on already *(app ≥ 1.1.0; an older app gets the wake request only when the screen is off
  or a screensaver runs)*. When the screen stays off: `KEYCODE_WAKEUP` over ADB.
- **`close_dialogs`**: sends Android's "close system dialogs", such as the notification panel. Asked for against
  Google TV's "launcher isn't responding" after standby; whether it closes that dialog is not tested yet.
  Through the app up to Android 11 *(app ≥ 1.1.0)*; from Android 12 Android refuses it to apps, so over ADB
  (`am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS`).
- **Turn off with the sleep key over ADB** (*Advanced install*): the media player's off and the Screen
  switch send `KEYCODE_SLEEP` over ADB, as the remote's power button does, instead of the app's
  device-admin lock, which on a TCL is a deep sleep only the physical remote wakes from. Saving refuses it
  without a tested ADB setup. With it on, the media player offers off also where the app cannot.
- **More about what is playing** *(app ≥ 1.1.0)*: media player attributes `media_subtitle`,
  `media_description`, `media_album_artist`, `media_disc_number` and `media_track_number`, when the
  session reports them. Not yet mapped to series, season and episode.
## [v2.0.1] — 2026-12-02 (ready for the Marketplace catalog)
No changes to how the integration works.
### Added
- **Category in the manifest** (`media_entertainment.tv_streaming`), so the Home Assistant
  Marketplace can place the integration under *Media & entertainment → TV & streaming*.

### Changed
- The HACS check in CI runs without `ignore`, as the Marketplace catalog requires. The brands
  check passes on the icon in `custom_components/pipup/brand/`.

## [v2.0.0] — 2026-11-25 (what is playing, seek, click, the app in front, a picture of the screen; with app 1.0.0)
Everything from the 1.32.0 and 1.33.0 test releases (PiPup #83, #88, #89), in one release, *with app 1.0.0*.
There is no 1.32.0 or 1.33.0 release. With these PiPup covers almost everything the Android TV (ADB)
integration offers, so both get a new major number. **Nothing breaks:** everything new is off until you
switch it on under *Advanced install*, and a TV on app 0.31.0 works as before. Asked for and tested by
@Ltek and @DragonFlye.
### Added
- **What is playing, in any app** *(app ≥ 1.0.0, media session access)*: the media player shows the app that
  holds the media session, **playing / paused / buffering / idle**, title, artist, album, position and
  duration, its **artwork** as the entity picture, and a **seek bar**. Action **`pipup.seek`** jumps to a
  `position` or by an `offset`.
- **Pressing a button in an app** *(app ≥ 1.0.0, click list)*: action **`pipup.click`**, and `click` / `wait`
  on **`pipup.launch_app`**, so one call opens a title and presses Play. `method`: `click` (default), `tap`
  (devices with touch input) or `ok` (focus and OK, as the remote does; below Android 13 OK goes over ADB).
  With `response_variable` both return each TV's answer, including `changed`.
- **The app in front** *(app ≥ 1.0.0, usage access)*: the media player's `source` is the app on screen, also
  on the launcher or in a menu, and `app_id` / `app_name` are that app when no session is active.
- **A picture of the screen** *(app ≥ 1.0.0, Android 11+)*: a **Screen** camera, and the screen as the media
  player's picture while nothing with artwork plays (renewed at most every 30 seconds). Saving makes a
  token and sends it over ADB; the app answers only to that token. The token is left out of diagnostics.
- **Advanced install** got four switches, each applied over ADB when you save: *What is playing (media
  session access)*, *Apps PiPup may press buttons in*, *The app in front (usage access)* and *A picture of
  the screen*. Only what you change is sent. An error is shown at the section, and saving refuses an option
  the app on the TV is too old for.
- **Beta versions of the app** (*Advanced install*): the update entity also offers the app's test releases
  and installs them over ADB.
- **`poster_mode`** on `pipup.show` *(app ≥ 1.0.0, PiPup #87 by @rshadow)*: `fit`, `fill`, `stretch` or
  `center` places the poster without it resizing the media area.
- **`software_decoder`** on `pipup.show` and a per-TV **Video decoder** option *(app ≥ 0.17.2)*, for TVs
  that freeze on stacked video popups while live TV holds the hardware decoder (#60, @bboykaos).
- Media player attributes `media_access`, `click_service` and `click_packages`, to check the set-up.
### Changed
- **Play, pause, stop, next and previous reach the playing app**: with media session access they go into
  the app's session (Plex ignored the media key). A TV without a session but with a tested ADB setup gets
  the key over ADB.
- **Waking is checked**: `media_player.turn_on`, the screen switch and `pipup.launch_app` send
  `KEYCODE_WAKEUP` over ADB when the app could not turn the screen on (on a TV with a tested ADB setup).
- An ADB install brings back the control service, the media listener and usage access when the reinstall
  switched them off, and restarts the control service so it gets the new version's capabilities.
### Fixed
- A `null` entry in the TV's accessibility list is dropped when ha-pipup next writes the list.
### Upgrading
- From 1.31.0: install 2.0.0 and restart Home Assistant, then update the app to 1.0.0 with the update entity.
  Switch the new parts on afterwards under *Advanced install*: they need app 1.0.0 on the TV first.

## [v2.0.0b1] — 2026-11-15 (test release: last beta before 2.0.0)
Pre-release for testing *(app 1.0.0-beta.1)*; HACS only offers it with *Show beta versions* on. The next
release is **2.0.0**, with app **1.0.0**: everything from the 1.32.0 and 1.33.0 betas in one release.
PiPup now covers almost everything the Android TV (ADB) integration did, so both get a new major number.
Nothing breaks: there is no 1.32.0/1.33.0 (app 0.32.0/0.33.0) release, and where this changelog or the
README says "app ≥ 0.32.0" or "≥ 0.33.0", app 1.0.0 has it.
### Fixed
- **An error in *Advanced install* is now shown at that section**, not at the top of the form. The form
  is long, so after changing a switch at the bottom the reason it was not saved was out of sight, and it
  looked as if the settings did not stick (PiPup #91, @Ltek). The two "needs a newer app" messages now
  also say that nothing was saved and to update the app first, and name app 1.0.0.

## [v1.33.0b1] — 2026-11-14 (test release for PiPup #88 and #89: the app in front, a picture of the screen)
Pre-release for testing *(app ≥ 0.33.0, test build 0.33.0-beta.1)*; HACS only offers it with *Show beta versions* on.
Asked for by @Ltek (PiPup #83) and @DragonFlye (#61). Both are off until switched on under *Advanced install*.
### Added
- **The app in front** *(app ≥ 0.33.0)*: option *The app in front (usage access)*, granted over ADB when
  you save. The media player's `source` is then the app on screen, also when nothing plays, and `app_id` /
  `app_name` are that app when no media session is active. Without the option `source` stays the app PiPup
  launched last.
- **A picture of the screen** *(app ≥ 0.33.0, Android 11+)*: option *A picture of the screen*. Saving makes
  a token, sends it to the app over ADB and switches on PiPup's control service. That adds a **Screen**
  camera, and the media player shows the screen while nothing with artwork plays (renewed at most every
  30 seconds). No picture while the screen is off; protected video comes out black. Switching it off clears
  the token on the TV. The token is left out of diagnostics.
### Changed
- Emptying the click list no longer switches the control service off while the screenshot is on, and the
  other way round: the two share that service.
- An ADB install grants usage access again when the option is on.

## [v1.32.0b4] — 2026-11-13 (fourth test release for PiPup #83: play/pause to the session, artwork, video decoder)
Pre-release for testing *(app ≥ 0.32.0, test build 0.32.0-beta.4)*; HACS only offers it with *Show beta versions* on.
### Added
- **Artwork on the media player** *(app ≥ 0.32.0-beta.4)*: the media session's picture (cover, poster or
  the app's icon, whatever the app publishes) is the entity picture, served through Home Assistant's image
  proxy. It follows the app's `artKey`, so a new title brings a new picture. Asked for by @DragonFlye (#61).
- **`software_decoder` on `pipup.show`** *(app ≥ 0.17.2)* and a per-TV **Video decoder** option
  (auto / hardware / software) for the video route (`video_url`, `camera_mode: stream`). The call wins over
  the option; *auto* leaves the choice to the app, as before. A TCL with MediaTek on Android 8 froze on
  stacked video popups while Live TV held the hardware decoder, and played them in software without
  trouble. Asked for by @bboykaos (#60).
- **`poster_mode` on `pipup.show`** *(app ≥ 0.32.0-beta.4, PiPup #87 by @rshadow)*: `fit`, `fill`,
  `stretch` or `center` places the poster in the media area without the poster resizing that area (a 4:3
  snapshot over a 16:9 stream). Left out, nothing changes.
### Fixed
- **Play, pause, stop, next and previous reach the playing app.** @Ltek's TCL with Plex ignored all of
  them (PiPup #83): the app sent media-button events, which Android routes in a way Plex does not act on.
  App 0.32.0-beta.4 sends them to the app's media session instead. A TV without a session (no media
  access, nothing reported, an older app) but with a tested ADB setup now gets the key over ADB, pressed
  in the app on screen as the remote does. The media player's buttons and `pipup.send_key` take the same
  route; home and back still go through the app.

## [v1.32.0b3] — 2026-11-11 (third test release for PiPup #83: `method: ok`, waking over ADB, beta APKs)
Pre-release for testing *(app ≥ 0.32.0, test build 0.32.0-beta.3)*; HACS only offers it with *Show beta versions* on.
### Added
- **`method: ok` on `pipup.click` and `pipup.launch_app`** *(app ≥ 0.32.0-beta.3)*: the app gives the view the
  focus and OK is pressed, the way the remote does. On Android 13+ the app presses OK; below that only ADB
  can, so ha-pipup sends `KEYCODE_DPAD_CENTER` over ADB when the app answers that it focused the view
  (`pressed_over_adb: true`; `changed` is then unknown). Needs a tested ADB setup on that TV (*Advanced
  install*: install method ADB, media access or a click list); without it the call fails with that hint.
  Why: `tap` cannot work on most TVs. Android drops taps from apps on Android 11 without a touchscreen and
  on Android 12+ without `faketouch`; @Ltek's TCL answered "the tap was cancelled" every time.
- **Beta versions of the app** (*Advanced install*): the update entity also offers the app's prereleases
  and installs them over ADB. Only with the ADB install (the app's own update only knows releases);
  saving it with another install method says so. Asked for by @Ltek, to test fixes sooner.
### Fixed
- **Waking a TV the app could not wake.** `media_player.turn_on`, the screen switch and `launch_app` (with
  `wake`) now check the app's answer *(app ≥ 0.32.0-beta.3: `reached`)* and send `KEYCODE_WAKEUP` over ADB
  when the screen stayed off, on a TV with a tested ADB setup (a warning in the log otherwise).
  `launch_app` wakes a TV whose screen is off before it opens the app. On @Ltek's TCL the app's wake left
  the screen off and Plex was opened on a dark TV.
- **A `null` entry in the accessibility list is dropped** when ha-pipup next writes the list. The readme's
  hand-written append before app 0.32.0 kept it (`null:nl.rogro82.pipup/…`); harmless, but untidy.

## [v1.32.0b2] — 2026-11-09 (second test release for PiPup #83: tap, longer wait, `changed`)
Pre-release for testing *(app ≥ 0.32.0, test build 0.32.0-beta.2)*; HACS only offers it with *Show beta versions* on.
### Added
- **`method` on `pipup.click` and `pipup.launch_app`** *(app ≥ 0.32.0-beta.2)*: `click` (an accessibility
  click, the default) or `tap` (a touch on the centre of the view). Plex (React Native) ignores the click:
  @Ltek's test found `action-button-watch` and "clicked" it, but the film only started with a real touch.
- **Both actions can respond** (`response_variable`): per TV the app's answer under `tvs`, with `method` and
  **`changed`** *(app ≥ 0.32.0-beta.2)*: whether the pressed view left the screen, moved, or its app left the
  front within 1.5 s. A hint: a button that only changes its own label reads as `false`.
### Changed
- **`wait` up to 30 s** (was 15): a cold start of Plex took longer than 10 s. Apps before 0.32.0-beta.2
  still stop at 15 and answer 400 above that.
- **The control service is switched off and on** when the click list is saved while it is already on, and
  after an ADB install that it survived. After an app update Android keeps binding an enabled service with
  the old version's capabilities: going from app beta.1 to beta.2 it could not tap until restarted.

## [v1.32.0b1] — 2026-11-08 (test release for PiPup #83: what is playing, seek, press a button)
Pre-release for testing *(app ≥ 0.32.0, test build 0.32.0-beta.1)*; HACS only offers it with *Show beta versions* on.
### Added
- **What is playing, in any app** (PiPup #83, suggested by @Ltek). With media session access the media player
  shows the app that holds the media session: **playing / paused / buffering / idle**, title, artist, album,
  position and duration, and `app_id` / `app_name`. It also gets a **seek bar** (`media_player.media_seek`).
  Without the access, or with an older app, the media player behaves exactly as before.
- **`pipup.seek`**: to a `position` (seconds), or by an `offset` (± seconds, e.g. −10 for "back ten seconds");
  optional `package` to seek that app's session.
- **`pipup.click`**: presses a view in an app by its resource ID or Compose test tag (`package`, `id`, `wait`
  up to 15 s for the view to appear), for example Plex's `action-button-watch`. **`pipup.launch_app`** got
  `click` and `wait`, so one call opens a title and presses Play.
- **Advanced install** has two new fields, applied over ADB when you save: **What is playing (media session
  access)** and **Apps PiPup may press buttons in**. The second one switches the app's separate control
  service on (a list) or off (empty) and hands the app the list. Both only change what you change: a grant
  given earlier with ADB stays as it is.
- Media player attributes `media_access` (`granted` / `not_granted` / `low_ram`), `click_service` and
  `click_packages`, to check the set-up.
### Changed
- An ADB install now also brings back the app's control service and media listener when the reinstall switched
  them off, not only the screen-off accessibility service.

## [v1.31.0] — 2026-11-08 (video buffer; automatic updates and reload on the device page)
### Added
- **`buffer_ms` on `pipup.show`** for `video_url` and camera streams *(app ≥ 0.31.0, older apps ignore it)*
  (PiPup #79). ExoPlayer buffers 2.5 s before it starts, so an RTSP popup ran 3–4 s behind the camera, too
  late to talk back through an intercom or doorbell. With `buffer_ms: 150` it is about 1 s. 100–10000 ms.
- **Automatic updates switch** on the device page (#53, suggested by @Ltek): the same option as in
  Advanced install, so an automation can pause the updates. Turning it on is refused where the nightly
  update could not install by itself (Android < 12 with the app's own update); the install method and the
  quiet window stay in the options. Not created with the update source `off`.
- **Reload button** on the device page (#53): reloads the TV's entry. A HACS update of ha-pipup itself
  still needs a Home Assistant restart.
### Changed
- The default-position select and the new switch redraw at once after a change in the options flow,
  instead of at the next poll or push.

## [v1.30.3] — 2026-11-08 (ready for Home Assistant 2026.12: a TV at a new address)
### Fixed
- **A TV that moves to a new IP address is picked up again on Home Assistant 2026.12** (#55, reported by @Ltek).
  When discovery (or adding the TV again) finds it at another address, the config flow updates the entry. Until now
  Home Assistant then reloaded the entry itself and logged *"has an update listener and should use it for scheduling a
  reload"*. From 2026.12 Home Assistant leaves that reload to the integration's update listener, which did not look at
  the address, so PiPup would have kept talking to the old one. The listener now reloads when host or port changed, and
  the flow no longer asks Home Assistant to do it. On 2026.11 and earlier nothing changes except that the warning is gone.
### Docs
- Release links added for v1.11.0 and later at the bottom of this file.

## [v1.30.2] — 2026-11-04 (no Install popup while Home Assistant updates; keep-alive example)
### Fixed
- **The app's own "update available" popup stays away while automatic updates are on** *(app ≥ 0.30.1)*
  (PiPup #76). Its Install button took the remote's focus, so an OK meant for Plex or Prime Video
  started an install, and on Android < 12 the confirmation then took over the screen. Every request
  now carries `X-HA-PiPup-Auto-Update: on|off`, `on` only when the nightly update can actually install
  on that TV (the same test as the nightly run, now one function).
### Docs
- **TCL keep-alive example:** it now runs only while the home screen is in front (`app_id` of the
  Android TV media player), instead of whenever the TV is not `playing`. The integration decides
  `playing` per app, so the restart (open PiPup, press Home) could throw you out of a film (PiPup #76).
  The section now starts with the app's accessibility service, which usually makes the automation
  unnecessary.

## [v1.30.1] — 2026-10-25 (ADB install on slow TVs)
### Fixed
- **ADB install broke off after 10 s** on TVs where `pm install` takes longer (a TCL: 12.7 s). adb-shell
  caps its wait for the next bytes at the read timeout, so the 2-minute wait passed in 1.29/1.30 was cut
  to 10 s. HA then reported "the ADB connection dropped" while the TV finished the install on its own;
  the permissions were not re-granted. Both timeouts are now 2 minutes, and a TV that closes the
  connection is reported at once instead of keeping Home Assistant busy until the timeout.

## [v1.30.0] — 2026-10-25 (automatic updates)
### Added
- **Automatic updates** in *Advanced install* (#49): a new app release is installed by itself inside a
  quiet window (default 03:00–05:00), one TV at a time, once a night, never while a popup is on screen,
  and on a TV that is on the app is never opened. App self-update where it is silent (Android 12+),
  ADB below; a skipped version is left alone. Success = a logbook entry; a failure retries the next
  night, with a repair after three failed nights or at once for something to fix on the TV. Attributes
  `auto_update`, `last_auto_update`, `auto_update_failures` on the update entity, restored after a restart.

## [v1.29.0] — 2026-10-25 (Advanced install: built-in ADB install)
### Added
- **Advanced install** in the options (gear icon), a collapsed section per TV: install method (*App
  self-update*, the default and the old behaviour; *Auto*: app on Android 12+, ADB below; *ADB*), ADB port
  and ADB key (PiPup's own `pipup_adbkey`, or the Android TV integration's key). Choosing Auto or ADB tests
  the connection on save and walks you through *Allow debugging from this computer?* on the TV.
- **Install over ADB** on the update entity, without a remote press on Android < 12 (PiPup #76, #49):
  the same steps as `install.sh` in pure Python (`adb-shell`, the library core's Android TV integration
  uses), so it works on Home Assistant OS. APK checked against the release's sha256 and not kept
  in memory afterwards; app-ops re-granted; never uninstalls. Attribute `install_method` on the update
  entity; `requires_remote` is false with ADB.
### Dependencies
- `adb-shell[async]>=0.4.4`: Home Assistant core already ships it for `androidtv`, so it follows core's version.

## [v1.28.1] — 2026-10-24 (full-screen popups)
### Added
- **`fullscreen`** in `pipup.show` *(app ≥ 0.29.1)*: the popup window covers the whole screen, system
  bars included (PiPup #73). `grid_fullscreen` sets it too, so a camera wall is no longer clipped on a
  device with system bars. No version gate: an older app ignores the field.
### Docs
- Three examples with the new TV control and camera wall: doorbell (pause + camera wall), a dashboard button
  (app + volume) and bedtime (pause + info card).

## [v1.28.0] — 2026-10-23 (TV control, camera wall, blueprints)
### Added
- **Media player per TV** *(app ≥ 0.29.0)*: the installed apps as sources (select = start), media keys
  for play/pause/stop/next/previous, volume up/down/mute, a volume slider where the volume is not fixed
  (HDMI-CEC), on/off through the screen routes. Created only when the app reports TV control.
- **`pipup.launch_app`** (package and/or deep link, `wake`) and **`pipup.send_key`** (media keys,
  home, back) *(app ≥ 0.29.0)*; a TV on an older app gets an error naming the version it needs.
- **`grid`** in `pipup.show` *(app ≥ 0.29.0)*: a camera wall of up to nine WHEP streams, with
  `grid_columns`, `grid_fullscreen` (centred, no padding unless given) and `grid_labels`.
- **Blueprints**: *Info card on the TV* (script) and *Appliance done* (automation, with a running
  helper and a 5-minute safety net). Both tested in Home Assistant in the test suite.
- English and Dutch labels for every new field.

## [v1.27.0] — 2026-10-14 (camera popup look, button style, video height)
All contributed by @pelkiegr (ha-pipup #42, #43, #44; app side PiPup #69-#71). *(app ≥ 0.28.0)*; every field
is sent only when set and an older app ignores it.
### Added
- **`live_badge`**, `live_badge_color`, `live_badge_position`, **`media_full_bleed`** and **`buttons_inline`**
  in `pipup.show` (#44): the camera popup look.
- **`button_color`**, `button_focus_color`, `button_text_color`, `button_border_color`,
  `button_corner_radius` (#43): button style.
- **`media_height` now also applies to video popups** (`camera_entity` stream/mjpeg and `video_url`) as
  `media.video.height` (#42). Only a per-call value is sent: the per-TV default (360 on existing setups)
  would otherwise change every video popup's poster sizing.

## [v1.26.0] — 2026-10-14 (popup stacking)
### Added
- **`stack: vertical | horizontal | none`** in `pipup.show` *(app ≥ 0.27.0)*: line a popup up with
  the other stacking popups at the same position instead of overlapping them (PiPup #64, requested by
  @bboykaos). There is a per-TV default under *Configure* (*Default stacking*), and `none` overrides it
  for one call. No version gate: an older app ignores the field. English and Dutch labels.
### Docs
- "Which camera route?": a TV where the poster shows but WHEP video never comes may have a small UDP
  receive buffer (256 KB on a Nokia 8010); keep the camera's keyframes under ~220 KB or use the
  sub-stream for that TV. Links to the measurement recipe in the app README.

## [v1.25.0] — 2026-10-11 (center left / center right)
### Added
- **`position: center_left` and `center_right`** *(app ≥ 0.26.0)* — the 3×3 grid is complete
  (PiPup #62, requested by @bboykaos). Available in `pipup.show`, the default-position option and the
  overlay entities; English and Dutch labels. Gated like `top_center`/`bottom_center`: on an older app
  the action reports an error for that TV instead of sending an ordinal the app would reject.
### Docs
- **Upgrade note for `pipup.dismiss` without `popup_id`** (README). Since 1.22.0 / app 0.24.0 it removes
  only a popup shown without an id; popups shown with `popup_id` stay up, silently. Automations written
  for ≤ 1.21 that dismiss without an id must now pass the `popup_id` (or `all: true`). The v1.22.0
  entry below now says so too. The camera example uses `condition: trigger` instead of a template.

## [v1.24.1] — 2026-10-08 (audit fixes)
### Fixed
- **Button presses are bound to their popup.** The single-use token was checked, but the
  `pipup_button` event then took `popup_id`, `button`, `label`, `device_id` and `device_name` from the
  callback body, so whoever held a token could fire any button for any popup or TV. The token now
  records the popup id, its buttons and the TV; a press only counts for a button that was on that
  popup, and the event carries those issued values. Event keys and their meaning are unchanged.
- Diagnostics no longer contain the push webhook id (`push_webhook_id` is redacted).
- Removing an overlay now takes its popup off the TV when it is up; before, it stayed on screen.
- Deleting a PiPup entry now clears the TV's push webhook, takes its overlays off the TV (when the TV
  answers) and removes `.storage/pipup.overlays.<entry_id>`. Best effort: it never blocks the removal.
- A push arriving between removing an overlay and the entry's reload no longer raises `KeyError`.
- After an app install with the release source unreachable (no latest tag), the update entity kept
  showing "installing" and the TV was polled every 2 s for 15 minutes. Any version change after
  Install now ends the progress.
- The app-version gate counts a build like `0.25.0-rc1` or `0.25.0-debug` as 0.25.0, and an
  unparseable installed version (`unknown`) no longer raises in the update entity.
### Changed
- `pipup.show` and `pipup.dismiss` call all targeted TVs at once instead of one after another, so an
  unreachable TV no longer delays the others. Errors are reported as before (one message, per TV).
  A TV with push no longer gets the extra 0.5 s wait plus `/state` read after the call: the app
  pushes the change itself. Polled TVs keep it.
- The release check runs once per source at a time (several TVs starting together make one request)
  and a failed check is remembered for 15 minutes instead of being retried on every poll.
- A webhook that cannot be set (no internal URL, app refusing it) is logged as a warning once, then
  at debug level until the problem changes or is solved, instead of on every heartbeat.

## [v1.24.0] — 2026-10-07 (PiPup device under its TV)
Idea from [PR #31](https://github.com/mhoogenbosch/ha-pipup/pull/31) by [@aarya123](https://github.com/aarya123).
### Added
- The PiPup device now hangs under the TV it runs on (device page: "Connected via <TV>"). The TV is
  found among the devices of the **Android TV Remote** and **Android Debug Bridge** integrations on
  the same IP address, remote first, then the oldest device. Other integrations on that address
  (notifications, AirPlay, network trackers) are ignored: their devices are not the TV.
- Option **Parent device (TV)**: pick the TV yourself; empty = automatic.
- Linking runs at setup, when a device is added to the registry (a TV integration set up later) and
  when the options change — not on every poll or push.

## [v1.23.1] — 2026-10-07 (push after an app self-update)
### Fixed
- A TV whose entry loaded while it still ran an app without push (< 0.24.0) kept polling after the
  app updated itself; push only started at the next reload or a Sync. The coordinator now sets up
  push at the first poll that reports support.

## [v1.23.0] — 2026-10-07 (whep_url)
Companion to [app v0.25.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.25.0).
### Added
- **`whep_url`** on `pipup.show` *(app ≥ 0.25.0)*: a WebRTC stream played straight from a WHEP
  endpoint (go2rtc `/api/webrtc?src=<camera>`), without go2rtc's player page. Fire TV measurement:
  first frame after 2.3 s on average against 3.4 s for the page. `muted` defaults to true;
  `poster_url` and `transparent` apply. A TV with an older app gets an error from the action
  ("whep_url needs PiPup app 0.25.0 or newer") instead of a popup that fails on the TV.

## [v1.22.0] — 2026-10-07 (push, overlays, several popups at once, see-through popups)
Companion to [app v0.24.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.24.0). Built by
[David Bebawy (@davbebawy)](https://github.com/davbebawy) in his fork and adopted here with his
commits and authorship intact. Needs Home Assistant 2026.9 or newer (overlays are config subentries).
### Added
- **Push instead of poll** *(app ≥ 0.24.0)*: setup registers a local-only webhook per TV and sends its
  URL to the app. The app POSTs its state on every change, so popup, screen and overlay entities follow
  at once. Each push fires a **`pipup_event`** event (`event`, `reason`, `popup_id`, `shown_id`,
  `popup_ids`, `removed_id`, `replaced_id`, `device_id`, `pipup_id`, `device_name`). The integration
  sends the webhook again when the app reports it has none (after a reinstall). An app without push
  keeps the timed poll.
- **Breaking for `pipup.dismiss` without `popup_id`** *(note added 2026-10-10)*: with app ≥ 0.24.0 it
  removes only a popup shown without an id; a popup shown with `popup_id` stays on screen and no error
  is raised. Pass the `popup_id` (or `all: true`) in the dismiss.
- **Sync** button and `pipup.sync` action: read the TV's state now and re-send the webhook.
- **Overlays:** named web pages pinned over the TV picture. **Add overlay** on the integration page
  (a config subentry of the TV) gives a device `<name> overlay` with a **Show** switch (follows the
  pushed state), its settings as entities (Page, Layout, Position, Animation, Sound, Width, Height,
  Duration, Padding, Corner radius, Border width, Page opacity, Background opacity, Muted,
  Transparent, Custom URL, Title, Border color, Background color, Redraw on top) and a **Status**
  sensor that says why the popup left. A setting change while the overlay is up redraws it after 1 s.
  Settings are kept in `.storage/pipup.overlays.<entry_id>`. Option **Overlay pages** holds the page
  list, one `Name | URL` line each.
- **Several popups at once** *(app ≥ 0.24.0)*: sensor **Popups on screen**; **Current popup** keeps
  the top popup and gains a `popups` attribute (every id, in stack order), as does the popup binary
  sensor. `pipup.show` field `bring_to_front`; `pipup.dismiss` field `all`.
- `pipup.show`: `opacity` (0..1) and `transparent` (`web_url` pages with a transparent body show the
  TV) *(app ≥ 0.24.0)*.
- Option **App update source**: `github:owner/repo` (default `github:mhoogenbosch/PiPup`), a folder
  URL with `releases.json` (LAN mirror), or `off`. Sent to the app too; `off` also drops the update
  entity.
- Dutch translations for everything above; overlay positions include top/bottom center.
### Changed
- `pipup.dismiss` without `popup_id` removes the popup shown without an id *(app ≥ 0.24.0)*; the
  **Dismiss popup** button removes every popup.
- With push active the poll becomes a **60 s heartbeat** (was 15 s): a TV that sleeps or leaves the
  network still turns unavailable, since it cannot push that itself. (davbebawy's version stopped
  polling entirely.)

## [v1.21.0] — 2026-10-03 (app version sensor)
### Added
- **App version** diagnostic sensor per TV: the PiPup app version running on the TV, usable in templates,
  conditions and dashboards.
### Fixed
- The device's software version now follows the app on the TV. It was only set when the entities were
  created, so after a self-update the device page kept showing the old version until the next reload.
- The download percentage from 1.20.0 is now hidden while the TV is unreachable during the app restart that
  finishes an install. 1.20.0 checked the coordinator's `last_update_success`, which stays true because the
  coordinator returns its previous data when the TV does not answer, so the bar could freeze at its last value.

## [v1.20.0] — 2026-10-03 (update progress)
Companion to [app v0.23.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.23.0).
### Added
- The app update entity shows a **download percentage** while the TV downloads the new version
  *(app ≥ 0.23.0)*, then an indeterminate *installing* state until the new version runs. While an update
  runs the integration polls the TV every 2 seconds instead of every 15, so the percentage actually moves;
  it returns to the normal interval when the update has landed.
### Fixed
- The update entity now keeps showing *installing* until the new version actually runs on the TV (any app
  version). It declared Install but not Progress, and Home Assistant only reads an entity's own progress
  when it declares Progress; otherwise it uses its own flag, which is cleared as soon as the TV has
  accepted the request. The Install button therefore came back after a few seconds while the TV was still
  downloading, and pressing it again failed with "an update is already running".
- Starting an install while one is already running (from an action or automation) now raises a clear
  error instead of sending a second request to the TV.

## [v1.19.0] — 2026-09-30 (top and bottom center positions)
Companion to [app v0.22.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.22.0).
### Added
- **`top_center`** and **`bottom_center`** positions on `pipup.show` and in the per-TV default-position
  select: centered along the top or bottom edge *(app ≥ 0.22.0)*. Contributed by
  [@andrewm1205](https://github.com/andrewm1205) in #25.
### Changed
- `pipup.show` checks the app version per TV before sending one of these positions: an older app rejects an
  unknown position (the popup would never appear), so the action now reports an error for that TV and still
  shows the popup on the others.

## [v1.18.1] — 2026-09-30 (device registry lookup for HA 2026.10)
### Fixed
- Home Assistant 2026.10 deprecates `device_registry.async_get_device` (device identifiers are no longer
  unique across config entries; the call stops working in 2027.8) and logs a warning at every start. The
  integration now looks up its own device with `async_get_device_by_identifier`, scoped to its config
  entry, and falls back to the old call on Home Assistant versions that do not have it yet.

## [v1.18.0] — 2026-08-31 (announce version to the app)
Companion to [app v0.21.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.21.0).
### Added
- Every request now carries an **`X-HA-PiPup-Version`** header (read from the manifest, so it can never
  drift from the release). The app *(app ≥ 0.21.0)* shows it on its status screen and in `/state.haPipup`
  next to the recommended (= latest released) integration version — so the TV itself tells you when the
  HA side is behind.

## [v1.17.1] — 2026-08-31 (padding)
Companion to [app v0.19.1](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.19.1).
### Added
- **`padding`** on `pipup.show` (px): the popup's outer margin around its content; 20 = classic, 0 =
  near-borderless *(app ≥ 0.19.1)*.

## [v1.17.0] — 2026-08-31 (compact buttons; popup animations)
Companion to [app v0.19.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.19.0).
### Added
- **`button_size`** on `pipup.show` (sp) + per-TV default: button text and padding scale together, so a
  popup with buttons can be genuinely small *(app ≥ 0.19.0)*.
- **`animation`** on `pipup.show` (`fade`, `slide_left`, `slide_right`, `slide_top`, `slide_bottom`) + per-TV
  default; `none` in a call suppresses the default once. Plays when the popup is built and reversed on
  natural expiry; an update-in-place never re-animates *(app ≥ 0.19.0)*.

## [v1.16.0] — 2026-08-29 (notification sound; screensaver handling)
Companion to [app v0.18.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.18.0).
### Added
- **`sound`** and **`sound_volume`** on `pipup.show`: `"default"` plays the app's built-in chime, any other
  value is a URL to an audio clip; volume 0–1. Played once when the popup is newly shown, not on an
  update-in-place. Per-TV **default sound** in the options flow (empty = none); an explicit empty `sound`
  in a call suppresses the default for that call *(app ≥ 0.18.0)*.
- **`dismiss_screensaver`** on `pipup.show` and a per-TV default (on): the app ends an active screensaver /
  ambient mode before showing the popup, because on several Android builds the screensaver layer covers
  app overlays and Android 12+ lets it hide them. Turn off to keep the screensaver *(app ≥ 0.18.0)*.

## [v1.15.2] — 2026-08-29 (the post-show refresh no longer races the app)
### Fixed
- **v1.15.1's immediate refresh could still miss a brand-new popup.** The app answers `/notify` before
  the popup view exists: measured on a Nokia 8010, `/state` read ~20 ms after the reply still showed no
  popup, ~75 ms later it did (replacing an existing popup is in place and shows up at once). With the
  debounce gone, the refresh fired inside that window and the sensor stayed `off` until the next poll —
  the very thing 1.15.1 set out to fix. The post-call refresh now waits 0.5 s first; for `dismiss` the
  same delay lets the app finish tearing the popup down. Well under the time any automation needs.

## [v1.15.1] — 2026-08-29 (popup sensor is current right after show/dismiss)
### Fixed
- **The popup binary sensor lagged up to 15 s behind a `pipup.show`/`pipup.dismiss` call.** The refresh
  scheduled right after the call went through `async_request_refresh()`, which is debounced (10 s
  cooldown): whenever the regular 15-second poll had run recently, the "immediate" refresh was postponed
  to the end of the cooldown. `homeassistant.update_entity` took the same debounced path. An automation
  that reacts to a popup within seconds (e.g. adding a recognised face's name to a popup that just
  opened) therefore saw `off` while the popup was already on screen. The post-call refresh now uses
  `async_refresh()` — immediate, no debounce — so the sensor (id, duration, elapsed) is current within
  the round-trip to the TV. The 15-second poll is unchanged.

## [v1.15.0] — 2026-08-29 (poster: never an empty popup while the stream connects)
Companion to [app v0.17.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.17.0).
### Added
- **`poster_url`** on `pipup.show` — a still image shown over a `video_url`/`web_url` stream the moment
  the popup opens, faded out on the stream's first frame. Fills the seconds an RTSP handshake or a
  WebView start-up otherwise leaves empty *(app ≥ 0.17.0)*.
- **Automatic poster for `camera_entity`** (`mjpeg` and `stream` modes): a signed snapshot of the same
  camera (`/api/camera_proxy/…`) is sent as poster — no configuration needed. `snapshot` mode is
  unchanged (it *is* a still).
### Changed
- `camera_mode: stream` docstring/README no longer warn about freezing concurrent playback (app ≥ 0.16.0
  renders video in a TextureView).

## [v1.14.0] — 2026-08-25 (an icon beside the title and message)
Companion to [app v0.13.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.13.0).
### Added
- **`icon`** on `pipup.show` (an image URL) shown beside the title/message, with **`icon_position`**
  (`left` default / `right`) and **`icon_width`** (px). Position and width also have per-device defaults
  in the options flow *(app ≥ 0.13.0)*.

## [v1.13.1] — 2026-08-24 (honest about a confirmation waiting on the TV)
Companion to [app v0.12.1](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.12.1).
### Changed
- `requires_remote` now uses the app's authoritative `silent` flag (app ≥ 0.12.1) rather than guessing
  from the OS version, falling back to the version check for older apps.
### Added
- **`pending_confirmation`** attribute on the update entity — true while an install is actually waiting
  for the on-screen confirmation. With app ≥ 0.12.1 the TV is woken and shows a popup with an Install
  button at that moment, so a remote-initiated update no longer stalls invisibly on a sleeping TV.

## [v1.13.0] — 2026-08-23 (a button for the self-update permission)
Companion to [app v0.11.1](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.11.1).
### Added
- A **"Fix self-update permission"** button per TV (config category). Pressing it asks the app to open
  the "install unknown apps" screen on the TV. Neither HA nor the app can *grant* the app-op (that is
  shell/system only), so on a device that has blocked it (`errored`/`ignored`, e.g. a TCL that locks
  sideload installs) the button surfaces the exact **adb command** in its error instead of pretending
  it worked — matching the app's own status screen.

## [v1.12.0] — 2026-08-23 (a spinner that survives the poll window)
Companion to [app v0.11.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.11.0).
### Fixed
- **Pressing Install showed no progress at all.** The update entity's `in_progress` read the app's
  `installing` flag from the 15-second poll — but on Android 12+ the whole install takes a few
  seconds, so the flag was almost always gone again before the next poll and the version just jumped
  later. After our own install request the entity now reports progress until the installed version
  actually changes (or 15 minutes pass — the app's own abandoned-install deadline; on Android < 12
  that window is where someone confirms on the TV).

## [v1.11.2] — 2026-08-22 (audit fixes)
### Fixed
- **An indefinite camera popup could go dark after 24 hours** when the *per-device default* duration
  was 0 (indefinite) and the `pipup.show` call did not pass a duration itself: the MJPEG URL was signed
  for 24 h because only an explicit `duration: 0` in the call got the long signature. Only an explicit,
  finite duration now gets the short signature; everything else gets 30 days (a longer signature on a
  short popup costs nothing).
- The screen switch's settle-refresh timer is now cancelled when the entity is removed (and when a new
  toggle supersedes it) — it could fire after an entry unload and poke an unloaded coordinator.

## [v1.11.1] — 2026-08-22 (say why an app update failed)
### Added
- The **PiPup app** update entity now exposes `install_error` (the app's own reason from `/state`,
  e.g. a failed download or a rejected install session), `install_permission` (false after any
  `adb install -r`, which resets the app-op) and `requires_remote` (Android < 12 shows the system's
  install confirmation **on the TV**, which someone has to accept with the remote — without knowing
  that, a pending install looks like a hang). Field report: "the update failed" with nothing anywhere
  in HA saying why, while the app had the reason all along.

## [v1.11.0] — 2026-08-19 (carry the app's permission diagnosis)
Companion to [app v0.9.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.9.0).
### Added
- The **diagnostics download** now includes the app's own permission diagnosis *(app ≥ 0.9.0)*: per
  permission which activity handles its settings screen, whether that is a vendor placeholder, whether a
  background activity launch is allowed at all, and how the last fix attempt ended. That file is what to
  attach to a "the fix button does nothing" report, instead of asking the reporter for adb and a logcat.
### Changed
- `pipup.fix_permission` failures now carry the app's own explanation. App ≥ 0.9.0 returns a `reason` —
  most usefully that Android blocks starting an activity from the background unless the overlay
  permission is granted, which is exactly the case people press this for — and the message passes that
  through with the adb command appended, rather than a generic failure.

## [v1.10.1] — 2026-08-17 (schedule the reload in the update listener)
### Fixed
- Home Assistant logged *"Detected that custom integration 'pipup' has an update listener and should use
  it for scheduling a reload. This will stop working in Home Assistant 2026.12.0"*. Awaiting
  `async_reload` from inside the entry's own update listener races with setup retry; it now calls
  `async_schedule_reload`, which cancels the retry first and runs the reload in a task. Only reached when
  you change the polling interval in the options, so nothing else behaves differently.

## [v1.10.0] — 2026-08-17 (fix a TV's permissions from Home Assistant)
Companion to [app v0.8.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.8.0) — update the app on
your TVs too.
### Added
- **`pipup.fix_permission`** action — opens the app's own permission overview on the TV, the first missing
  permission, or a specific one. Errors are collected per device instead of aborting the whole call, so
  targeting several TVs still helps the ones that can.
- **Permission screen** button per TV, created only where the app reports the capability *(app ≥ 0.8.0)*.
- **`fixable_on_tv`** attribute on the permission sensor, listing what can be granted on screen on that
  particular device — so a dashboard only offers a button where it leads somewhere.
### Changed
- The overlay repair now fixes itself where the device allows it: press *Submit* and the system permission
  screen appears on the TV. Where it does not (Fire OS answers those intents with placeholders that do
  nothing) the flow aborts with the adb command instead of pretending.
- The coordinator asks the issue registry whether the repair issue still exists rather than comparing
  against the last value it saw. The repair flow closes its issue while the permission is still missing —
  without this, dismissing the repair would have buried the problem for good.

## [v1.9.1] — 2026-08-17 (verify a discovered address before moving an entry)
Recommended for everyone with more than one PiPup TV.
### Fixed
- **An entry could end up pointing at the wrong TV.** The app registers its service through `NsdManager`,
  which publishes under the *device hostname*, and Android TVs collide there — one stick claims
  `Android.local`, others `Android-4.local` and `Android-6.local`. Resolving a TV's service returned
  whichever device owned that generic hostname, and the entry was faithfully moved onto it.
  Now the device at a discovered address is asked whether it really reports that id before an existing
  entry is moved; a mismatch or unreachable host aborts with `address_mismatch`. The zeroconf confirm step
  checks the same before creating an entry. A genuine DHCP change still moves the entry, because the
  device at the new address confirms its own id.
- `model` and `manufacturer` are synced into the device registry alongside `sw_version`, so a device page
  that picked up the wrong hardware heals on the next poll.
### Notes
- Wondering whether an entry is wrong: compare the TV's `id` in `http://<tv-ip>:7979/state` with the entry.
  Repair by adding the integration again with the correct IP — the flow recognises the device id and moves
  the existing entry, keeping its entities, history and automations.

## [v1.9.0] — 2026-08-17 (screen switch, border styling, permission repair)
Companion to [app v0.7.0](https://github.com/mhoogenbosch/PiPup/releases/tag/v0.7.0).
### Added
- **Screen** switch per TV *(app ≥ 0.7.0)*: on = wake, off = standby, through the app's `POST /power`.
  Turning off needs a one-time adb grant on the TV; the capability shows up as the `can_sleep` /
  `sleep_method` attributes and `turn_off` raises an error naming the fix, rather than the entity silently
  not existing. The switch trusts its own last command for 20 seconds and schedules an extra refresh,
  because the app derives the screen state from `PowerManager.isInteractive`, which lags a poll behind a
  fresh wake.
- **`border_color`, `border_width`, `corner_radius`** on `pipup.show`, each overriding *its part* of the
  `urgency` preset. Also available as per-device defaults in the options flow. For the two numeric ones,
  **empty** means "no default" while **0** is a real value (no border / square corners).
- **Permission problem** binary sensor per TV, with each grant as an attribute, plus a **repair issue**
  when the overlay app-op is missing that carries the exact adb command and clears itself once the device
  reports the grant.

## [v1.8.2] — 2026-07-28 (the update entity polls again)
### Fixed
- The update entity actually polls again.

## [v1.8.1] — 2026-07-27 (version display is correct again)
### Fixed
- Device firmware stays in sync and a stale latest-release cache is refetched.

## [v1.8.0] — 2026-07-27 (Install button: the TV updates itself)
### Added
- An Install button on the update entity, so the TV pulls a new app version itself.

## [v1.7.1] — 2026-07-27 (last_popup attributes)
### Added
- `last_popup` attributes on the popup sensor.

## [v1.7.0] — 2026-07-19 (token-protected button callbacks)
### Added
- Token-protected callbacks for popup buttons, plus review fixes.

## [v1.6.1] — 2026-07-12 · [v1.6.0] — 2026-07-12
### Added
- Popup buttons, countdown bar and urgency presets; hassfest fix and a README refresh.

## [v1.5.1] · [v1.5.0] — 2026-07-11
### Added
- Discovery, connectivity sensor, notify platform and TTS; notify title support.

## [v1.0.0] – [v1.4.1] — 2026-07-03 … 2026-07-11
### Added
- First releases: sensors, button, select and update entity, name suffix, own brand images, `muted`
  (on by default), per-TV defaults for every field, and MJPEG camera mode as the safe default.

[v2.2.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.2.0
[v2.2.0b2]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.2.0b2
[v2.2.0b1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.2.0b1
[v2.1.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.1.0
[v2.1.0b7]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.1.0b7
[v2.1.0b6]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.1.0b6
[v2.1.0b5]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.1.0b5
[v2.1.0b4]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.1.0b4
[v2.1.0b3]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.1.0b3
[v2.1.0b2]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.1.0b2
[v2.1.0b1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.1.0b1
[v2.0.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.0.1
[v2.0.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.0.0
[v2.0.0b1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v2.0.0b1
[v1.33.0b1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.33.0b1
[v1.32.0b4]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.32.0b4
[v1.32.0b3]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.32.0b3
[v1.32.0b2]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.32.0b2
[v1.32.0b1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.32.0b1
[v1.31.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.31.0
[v1.30.3]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.30.3
[v1.30.2]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.30.2
[v1.30.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.30.1
[v1.30.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.30.0
[v1.29.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.29.0
[v1.28.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.28.1
[v1.28.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.28.0
[v1.27.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.27.0
[v1.26.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.26.0
[v1.25.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.25.0
[v1.24.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.24.1
[v1.24.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.24.0
[v1.23.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.23.1
[v1.23.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.23.0
[v1.22.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.22.0
[v1.21.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.21.0
[v1.20.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.20.0
[v1.19.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.19.0
[v1.18.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.18.1
[v1.18.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.18.0
[v1.17.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.17.1
[v1.17.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.17.0
[v1.16.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.16.0
[v1.15.2]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.15.2
[v1.15.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.15.1
[v1.15.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.15.0
[v1.14.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.14.0
[v1.13.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.13.1
[v1.13.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.13.0
[v1.12.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.12.0
[v1.11.2]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.11.2
[v1.11.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.11.1
[v1.11.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.11.0
[v1.10.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.10.1
[v1.10.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.10.0
[v1.9.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.9.1
[v1.9.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.9.0
[v1.8.2]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.8.2
[v1.8.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.8.1
[v1.8.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.8.0
[v1.7.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.7.1
[v1.7.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.7.0
[v1.6.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.6.1
[v1.6.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.6.0
[v1.5.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.5.1
[v1.5.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.5.0
[v1.4.1]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.4.1
[v1.0.0]: https://github.com/mhoogenbosch/ha-pipup/releases/tag/v1.0.0
