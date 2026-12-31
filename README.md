# 📺 PiPup — Home Assistant integration

Show popups on Android TV and Fire TV from Home Assistant: a message, the doorbell camera, buttons for the
remote, **for as long as you want**. And use the TV in return: start apps, press keys, see what is playing.

It works with the [PiPup app](https://github.com/mhoogenbosch/PiPup/releases) (this fork) on the TV. The
original Play Store version does not work: it lacks the `/state` endpoint and popups without an end time. Other
versions of PiPup are around as well: see [Another PiPup app on the TV](#another-pipup-app-on-the-tv).

**What you get**

- 💬 **Popups** with text, images, video, web pages and live cameras, up to nine cameras at once, several popups
  side by side, buttons, speech and sound: [`pipup.show`](#pipupshow).
- 📊 **Entities per TV**: is a popup up, is the screen on, does the TV answer, app updates: [Entities](#entities).
- 🔔 **Events** when someone presses a button or something changes on the TV, without polling: [Events](#events).
- 🎮 **TV control**: apps, keys, volume, screen on and off, and optionally what is playing, which app is in front
  and a picture of the screen: [TV control](#tv-control).
- 🪟 **Overlays**: a web page pinned over the picture, switched from a dashboard: [Overlays](#overlays).

Since 2.0.0 (with app 1.0.0) this covers almost everything the Android TV (ADB) integration offers. ADB is
needed only for what you switch on under [Advanced install](#advanced-install); there is no standing connection.

*(app ≥ x.y.z)* in this document is the version of the app on the TV a feature needs. A TV with an older app
ignores the field, unless the text says the action gives an error.

<a id="contents"></a>

## 🔗 Contents

- 📦 [Installation](#installation) and [Quick start](#quick-start)
- ⚙️ [Configuration](#configuration): [adding a TV](#adding-a-tv), [options](#options-per-tv),
  [Advanced install](#advanced-install), [app updates](#app-updates), [permissions](#permissions-on-the-tv)
- 📊 [Entities](#entities)
- ⚡ [Actions](#actions): [`pipup.show`](#pipupshow), [`pipup.dismiss`](#pipupdismiss), [the others](#other-actions)
- 🔔 [Events](#events)
- 📷 [Camera popups](#camera-popups): [which route](#which-camera-route), [camera wall](#camera-wall)
- 🎮 [TV control](#tv-control): [screen on/off](#screen-onoff), [keys](#the-remotes-other-buttons),
  [what is playing](#what-is-playing-and-seek), [click](#press-a-button-in-an-app-click),
  [the app in front](#the-app-in-front-and-a-picture-of-the-screen), [a picture](#a-picture-of-the-screen)
- 🪟 [Overlays](#overlays), [Blueprints](#blueprints) and [Examples](#examples)
- 🩺 [Troubleshooting](#troubleshooting) and [TCL Google TV](#device-notes-tcl-google-tv-needs-a-keep-alive-automation)
- 🔒 [Security](#security)
- ⬆️ [Upgrading](#upgrading), [Built on ha-pipup](#built-on-ha-pipup), [Credits](#credits), [Changelog](#changelog)

<a id="installation"></a>

## 📦 Installation

Home Assistant 2026.9 or newer.

**1. The app on the TV.** Install the [PiPup app](https://github.com/mhoogenbosch/PiPup#install) with the
`install.sh` or `install.ps1` from its release; that also gives the app permission to draw over other apps.

**2. The integration, from the Marketplace (recommended)**

1. Settings → Marketplace, and search for **PiPup**
2. Open it, install it and restart Home Assistant

The [Marketplace](https://www.home-assistant.io/integrations/marketplace/) is part of Home Assistant since 2026.11
and replaces HACS. On an older version, search for PiPup in HACS.

**Or by hand:** copy `custom_components/pipup` to your `custom_components/` and restart Home Assistant.

<a id="quick-start"></a>

## 🚀 Quick start

1. Settings → Devices & Services: the TV shows up as discovered. Press *Configure*. Not there? See
   [Adding a TV](#adding-a-tv).
2. Try it under Developer tools → Actions:

   ```yaml
   action: pipup.show
   target:
     entity_id: binary_sensor.pipup_living_room_popup
   data:
     title: Hello
     message: This is my first popup
     duration: 10
   ```

3. A camera, until you take it away:

   ```yaml
   action: pipup.show
   target:
     entity_id: binary_sensor.pipup_living_room_popup
   data:
     popup_id: driveway
     duration: 0
     camera_entity: camera.driveway
   ```

   and `pipup.dismiss` with `popup_id: driveway` removes it. With go2rtc or Frigate there is a
   [faster route](#which-camera-route).

Any entity of the TV works as the target, and so does the device. The [examples](#examples) have complete
automations.

<a id="configuration"></a>

## ⚙️ Configuration

<a id="adding-a-tv"></a>

### ➕ Adding a TV

TVs running the fork app ≥ 0.2.5 are **discovered automatically** — they show up under
Settings → Devices & Services as a discovered PiPup device; press *Configure*, optionally set a
name and a name suffix, done. Because entries key on the app's stable device id, they keep
working when the TV gets a different DHCP address.

Manual fallback (older app, or discovery blocked between VLANs): Settings → Devices & Services →
Add Integration → **PiPup** → enter the TV's IP and port (default 7979). Adding a TV that is already
configured is also the way to **correct its address**: the flow recognises the device id and moves the
existing entry to the new IP instead of creating a second one.

> **Why an address can go wrong** (fixed in 1.9.1): PiPup's mDNS service is registered under the
> *device* hostname, and Android TVs collide there — several sticks claim `Android.local`,
> `Android-4.local`, … So resolving one TV's service could hand back another TV's address, and the
> entry would quietly start polling (and showing popups on) the wrong TV, with its own correct device
> id in the announcement. Since 1.9.1 a discovered address is verified against the device before an
> existing entry is moved, and a mismatch aborts with `address_mismatch`.

If the TV already has a device from the Android TV Remote or Android Debug Bridge integration on the same IP
address, the PiPup device hangs under it (the remote is preferred). Another one can be picked with the option
*Parent device (TV)*.

<a id="options-per-tv"></a>

### 🎚️ Options per TV

Settings → Devices & Services → PiPup → the gear icon of the TV. The defaults are used when a `pipup.show` call
leaves the field out; a field in the call always wins.

| Option | What it does | Default |
|---|---|---|
| Polling interval | seconds between polls; not used when the app pushes (app ≥ 0.24.0) | 15 |
| App update source | `github:owner/repo`, a folder URL with `releases.json` and the APKs (a LAN mirror for TVs without internet), or `off`, which also drops the update entity. The app gets the same setting, so its own check agrees | `github:mhoogenbosch/PiPup` |
| Name suffix | added to all entity names of this TV, so several TVs stay apart in pickers | none |
| Parent device (TV) | the device the PiPup device hangs under | found by IP address |
| Overlay pages | the pages [overlays](#overlays) can show, one per line: `Name \| URL` | none |
| Default position | where popups appear; also a select on the device page | top right |
| Default duration | seconds; 0 = until dismissed | 30 |
| Mute audio by default | sound in a popup can freeze the picture on some TVs | on |
| Default notification sound | `default` = built-in chime, or a URL | none |
| End the screensaver before a popup | several Android versions draw the screensaver over popups | on |
| Default button text size | sp; 0 = the classic look | 0 |
| Default popup width | px; 0 = follows the content | 0 |
| Default popup animation / stacking | see [`animation` and `stack`](#pipupshow) | none |
| Video decoder | `auto`, `hardware` or `software` for video and camera streams; see `software_decoder` | auto |
| Default media width / height | px | 640 / 360 |
| Default title / message size and color, background color | 0 or empty = the app's own | the app's own |
| Default border color / width, corner radius | **empty** = no default, while **0** is a real value: no border, square corners | none |
| Default icon position / width | left or right; px | left / the app's own |
| Advanced install | everything over ADB, see below | |

<a id="advanced-install"></a>

### 🧰 Advanced install

<a id="built-in-advanced-install-1290"></a>

The section **Advanced install** in a TV's options (the gear icon) holds everything that goes over ADB:
installing app updates without a press on the remote, and the optional grants. The integration speaks ADB
itself, in pure Python, so this also works on Home Assistant OS (no `adb` binary needed). ADB is used only
for what you switch on here.

| Field | Values | Default |
|---|---|---|
| Install method | **App self-update** (as before) / **Auto** (app on Android 12+, ADB below) / **ADB** | App self-update |
| ADB port | the TV's network-debugging port | 5555 |
| Set lost permissions back over ADB | on / off, see [Lost permissions](#lost-permissions-set-back-over-adb) (2.3.0b2) | off |
| Automatic updates | on / off, see [Automatic updates](#automatic-updates) | off |
| Beta versions of the app | on / off, see [Beta versions](#beta-versions-of-the-app); needs the ADB install | off |
| Quiet window from / until | local time; may cross midnight, and the same start and end = all day | 03:00–05:00 |
| What is playing (media session access) | on / off — granted or withdrawn over ADB when it changes (app ≥ 1.0.0, see [What is playing, seek and click](#what-is-playing-and-seek)) | off |
| Apps PiPup may press buttons in | comma-separated packages; filled in switches PiPup control on, empty switches it off (app ≥ 1.0.0) | empty |
| The app in front (usage access) | on / off — granted or withdrawn over ADB when it changes (app ≥ 1.0.0, see [The app in front and a picture of the screen](#the-app-in-front-and-a-picture-of-the-screen)) | off |
| Watch Next (TV listings) | on / off — `READ_TV_LISTINGS` granted or revoked over ADB when it changes (app ≥ 1.1.0; needs *The app in front*) | off |
| A picture of the screen | on / off — saving makes a token, sends it over ADB and switches PiPup control on (app ≥ 1.0.0, Android 11+) | off |
| Watched TV values | system properties and settings keys to follow, separated by commas, see [TV values as sensors](#tv-values-as-sensors) | empty |
| Turn off with the sleep key over ADB | on / off — off on the media player and the Screen switch sends `KEYCODE_SLEEP` over ADB (2.1.0, see [The remote's other buttons](#the-remotes-other-buttons)) | off |

Turn on **network debugging (ADB)** in the TV's developer options first. Choosing Auto or ADB tests the
connection when you save. With a key the TV does not know yet, the TV shows *Allow debugging from this
computer?* and the options ask you to tick **Always allow** and press OK. ADB always signs with PiPup's
own key (`.storage/pipup_adbkey`, made on first use); since 2.2.0 there is no option to use another
integration's key (see [Upgrading to 2.2.0](#upgrading-to-220)).

After that, **Install** on the update entity installs over ADB: the latest release's APK is downloaded
(and checked against the release's sha256), pushed to the TV, installed with `pm install -r`, and
the app-ops a reinstall resets are granted again (overlay, install, `android:auto_start` on TCL, the
accessibility services, the media listener and usage access if they were on). The app's service is started
in the background; only if it does not
come back (TCL's vendor guard) is the app opened briefly, and the TV goes back to sleep if it was
asleep. It never uninstalls the app (that would lose its device id): a build with another signature is
reported instead. The update entity's `install_method` attribute shows `app` or `adb`, and
`requires_remote` is `false` with ADB.

**Waking over ADB** (2.0.0): when the app could not turn the screen on *(app ≥ 1.0.0 reports
that)*, `media_player.turn_on`, the screen switch and `pipup.launch_app` send `KEYCODE_WAKEUP` over the same
ADB connection, on a TV with a tested ADB setup. Seen on a TCL (Android 11).

Network debugging gives shell access to anyone on the LAN who is allowed by the TV, so it is opt-in and
off by default; the integration does nothing beyond what `install.sh` does.

<a id="app-updates"></a>

### 🔄 App updates

The **PiPup app** update entity follows the app's releases, and **Install** updates the app on the TV. The
attributes `install_error`, `install_permission` and `pending_confirmation` say why an install did not land.

#### The update button is silent only on Android 12+

Pressing **Install** on the update entity self-updates silently on **Android 12+**. On **Android < 12**
(most Fire TV sticks, older Android TV boxes) the operating system forces an on-screen confirmation for
*any* app-initiated install — the `REQUEST_INSTALL_PACKAGES` permission does not change that, and no app
can grant itself the way around it (that needs a system/privileged app, an MDM device owner, or root).
So on those TVs the button wakes the screen and shows a confirmation popup with an **Install** button
that has to be accepted once with the remote (app ≥ 0.12.1). The update entity's `requires_remote`
attribute is `true` for exactly these devices.

**Fully hands-off updates on Android < 12** are possible over ADB, because a **shell-initiated**
`adb install -r` has no on-screen confirmation on any Android version (only *app*-initiated installs do). 
[Advanced install](#advanced-install) does exactly that; `install.sh` is the route without the integration.

#### Lost permissions set back over ADB

Every reinstall of the app (by hand, `adb install`, or a build with the same key) resets its app-ops, and on a TCL
a switch to a Google TV kids profile does too. With **Set lost permissions back over ADB** on (off by default), the
integration sets them back as soon as the app reports one missing: overlay, install, `android:auto_start` on TCL,
and with those the accessibility service if it was on before (switched off by hand it stays off).

- It uses the same ADB port and key as the install, tests the connection when you turn it on, and needs network
  debugging to stay on.
- It runs at most once per 10 minutes per TV, and never during an app update, which sets them itself.
- A TV that cannot be reached is tried again. One that does not trust Home Assistant is not, so it does not show a
  prompt every 10 minutes: turn the option off and on, then accept the prompt on the TV.
- After three times in a row, each within an hour of the one before, it stops and raises a repair: something on
  the TV takes the permissions away or refuses them. It starts again once they are back, or when you turn the
  option off and on.
- **Not set back**: media session access and PiPup's control service (pressing buttons, a picture of the screen).
  Turn those off and on again in the options.

The result of the last round is in the diagnostics (`last_regrant`).

#### Automatic updates

<a id="automatic-updates-1300"></a>

**Automatic updates** (1.30.0, under *Advanced install*) installs each new release by itself inside a **quiet window**
(default 03:00–05:00 local time; a window may cross midnight):

- one TV at a time, and only when the TV is reachable and no popup is on screen;
- one attempt per night: a failure is retried the next night, not every few minutes;
- on a TV that is on, the app is never opened. The install itself never interrupts what is playing
  (only PiPup restarts); if the app does not come back by itself, it starts the next time the TV is
  switched on;
- the app's own update is used only where it is silent (Android 12+); a TV on Android < 12 needs the
  install method Auto or ADB, and the options say so;
- a skipped version (**Skip** on the update entity) is not installed;
- the app's own *update available* popup stays away (app ≥ 0.30.1, ha-pipup ≥ 1.30.2): its Install
  button would take the remote's focus from whatever is playing. Every request tells the app
  (`X-HA-PiPup-Auto-Update`), and `/state.update.haManaged` shows it on the TV's side.

Since 1.31.0 there is also an **Automatic updates** switch on the device page (not with the update source
`off`). It sets the same option, so an automation can pause the updates, for example during a party or on a
TV that is being moved. Turning it on is refused on a TV that could not install by itself (Android < 12 with
the app's own update): set the install method under the gear icon first, which also tests ADB. The quiet
window stays in the options. With ADB the switch does not test the connection; a TV that refuses shows up as
a repair after the first night.

A success only writes a logbook entry such as *PiPup app updated 0.29.2 → 0.30.0 (ADB)*. A failure
is logged and counted; a repair appears after three failed nights, or at once when something on the TV
needs fixing (debugging not allowed, a build with another signature, a key that cannot be read). It
disappears after the next successful update. The update entity shows `auto_update`,
`last_auto_update` (time, result, versions, method) and `auto_update_failures`.

#### Beta versions of the app

With **Beta versions of the app** on (2.0.0, under *Advanced install*), the update entity also offers the app's
prereleases (such as 1.0.0-beta.1) and installs them over ADB, for trying a fix before it is released.
Only with the ADB install, because the app's own update only knows releases. With automatic updates on, the
TV also gets betas at night. Switched off again, a TV on a beta moves on with the next release.

#### Alternative: install.sh

The integration's own ADB install needs none of this. For a TV you rather update from another machine: the
`install.sh` shipped with each [app release](https://github.com/mhoogenbosch/PiPup/releases) does the
whole thing — download the latest APK, `adb install -r`, re-grant the two app-ops that every reinstall
resets, and start the service. Call it from Home Assistant with a `shell_command`:

```yaml
# configuration.yaml — adb must be available where Home Assistant runs (see note below)
shell_command:
  pipup_update_firetv: >-
    /config/pipup/install.sh 192.168.1.10 192.168.1.11
```

Then update those TVs on a schedule, or when the integration reports a newer version is available:

```yaml
alias: PiPup silent update (Android < 12)
description: adb-installs the latest APK on TVs that cannot self-update silently
triggers:
  - trigger: time
    at: "04:30:00"          # nightly; or trigger on the update entity below
conditions:
  # only bother when an update is actually available and the TV needs the remote route
  - condition: state
    entity_id: update.pipup_living_room_pipup_app
    attribute: requires_remote
    state: true
  - condition: template
    value_template: >-
      {{ is_state('update.pipup_living_room_pipup_app', 'on') }}   {# on = update available #}
actions:
  - action: shell_command.pipup_update_firetv
```

Notes:
- **adb has to be available where Home Assistant runs.** Home Assistant OS does not ship it — use a
  separate always-on host (a Pi/PC) with `android-tools-adb` that runs the script, or an ADB add-on. On
  Home Assistant Container/Core, install `android-tools-adb` in that environment.
- Enable **ADB debugging** on each TV once, and authorise that host's adb key on the TV.
- On a **TCL Google TV**, add `--wake` (its vendor guard freezes a background-started service); on other
  devices the install is silent and leaves the screen untouched.
- `install.sh` re-applies `SYSTEM_ALERT_WINDOW` and `REQUEST_INSTALL_PACKAGES` after the install, so the
  overlay stays working — an `adb install -r` resets both.

<a id="permissions-on-the-tv"></a>

### 🔑 Permissions on the TV

The app needs one permission to show anything: *display over other apps*. Without it the TV accepts every popup
and shows **nothing**. A reinstall with `adb install -r` resets it. The **Permission problem** sensor then goes
on and Home Assistant raises a **repair**.

> [!NOTE]
> **Google TV kids profiles on a TCL:** switching to a kids profile takes the permissions away from PiPup, and they
> do not come back in the main profile (seen on a TCL 55C7K, Android 14). Let the integration
> [set them back over ADB](#lost-permissions-set-back-over-adb). Popups probably do not show in the kids profile
> itself.

| Permission | For | Where to give it |
|---|---|---|
| Display over other apps (overlay) | every popup, starting apps | PiPup on the TV → **Fix**, or ADB |
| Install unknown apps | the app updating itself | PiPup on the TV → **Fix**, the **Fix self-update permission** button, or ADB |
| Screen off (device admin or accessibility) | turning the screen off | ADB, or **Fix** where the TV has a screen for it. See [Screen on/off](#screen-onoff) |
| What is playing (media session access) | title, state, seek bar | [Advanced install](#advanced-install), or **Fix** on the TV (app ≥ 1.5.0) |
| The app in front (usage access) | which app is open | [Advanced install](#advanced-install), or **Fix** on the TV (app ≥ 1.5.0) |
| Notifications (Android 13+) | the app's own notification; popups work without it | **Fix** on the TV (app ≥ 1.5.0) |
| Clicking, Watch Next, a picture of the screen | see [TV control](#tv-control) | ADB only: [Advanced install](#advanced-install) |

**Fix on the TV:** open PiPup from the launcher. Its status screen lists what is missing, with a **Fix** button
next to it. What you allow there works at once; the matching switch under *Advanced install* may stay off.

**From Home Assistant** (app ≥ 0.8.0) the **Permission screen** button, the repair and
[`pipup.fix_permission`](#other-actions) put the right screen on the TV, where it takes a press on the remote. The
sensor's `fixable_on_tv` attribute lists for which permissions that works. Neither Home Assistant nor the app can
*grant* them. Where a TV has no such screen (Fire OS answers with placeholders that do nothing), or blocks the
permission itself, the action fails with the adb command in its message.

> [!NOTE]
> **The overlay permission cannot be fixed from Home Assistant.** Android blocks an app in the background from
> opening a screen unless it already has that very permission. Open PiPup on the TV and use **Fix** there, or
> grant it over adb.

**Over adb, use `--user 0`**, as in the commands here: it gives the permission to the TV's main profile, where PiPup
runs. Without it, adb uses the profile that is on screen at that moment, a kids profile for instance. `install.sh` (app
≥ 1.5.1-beta.1) and [Advanced install](#advanced-install) (since 2.3.0b1) do this for you.

<a id="another-pipup-app-on-the-tv"></a>

### 🔀 Another PiPup app on the TV

PiPup is open source, and several versions of it exist besides the original in the Play Store. They have the same
name and use the same port, so they are easy to mix up. This integration works with the app from
[mhoogenbosch/PiPup](https://github.com/mhoogenbosch/PiPup/releases) only. Since 2.3.0b1 it checks which one answers,
and raises a **repair** when it is another:

| Repair | What is on the TV | What works |
|---|---|---|
| *Another PiPup app runs on …* | the original, or a version without `/state` | nothing: the TV shows as not connected |
| *… runs another version of PiPup* | a version that answers in the same format | maybe a part, untested. App updates are not offered: Android refuses ours over an app with another signature. Fine with that? Choose **Ignore** |

**To switch to the right app:**

1. Uninstall the other PiPup on the TV: Settings → Apps → PiPup. Android does not install one over the other.
2. Install the [right app](https://github.com/mhoogenbosch/PiPup#install) and give it its
   [permissions](#permissions-on-the-tv).
3. The repair disappears by itself. Usually the TV keeps working under its existing entry; if Home Assistant
   discovers it as a new TV, see [Removing a TV](#removing-a-tv) for the old one.

The repair comes only after two such answers in a row, and never because a TV is off. While *adding* a TV, the same
check gives an error in the form.

<a id="entities"></a>

## 📊 Entities

Each TV is a device with the entities below. Entity IDs follow the name of the TV and of the
entity, for example `binary_sensor.pipup_living_room_popup`; with Home Assistant in another language the second
part is translated.

| Entity | Type | What it says or does |
|---|---|---|
| **Popup** | binary sensor | on while a popup is visible. Attributes `popup_id`, `duration`, `indefinite`, `elapsed`, `popups` |
| **Screen** | binary sensor | on while the TV screen is on (app ≥ 0.2.3) |
| **Connectivity** | binary sensor | on while the TV answers. Fire TV sticks cut their network in standby: the other entities then keep their last state or say *unknown*, so trigger on this sensor going from off to on |
| **Permission problem** | binary sensor | on when a permission is missing, with each grant as an attribute. See [Permissions on the TV](#permissions-on-the-tv) |
| **Current popup** | sensor | the id of the popup on top; attribute `popups` lists all, `last_popup` says what was last sent, also after it closed |
| **Popups on screen** | sensor | how many are up (app ≥ 0.24.0) |
| **Popups shown** | sensor | counter since the app started |
| **App version**, **App uptime** | sensor | diagnostics |
| the TV's own name | media player | sources, transport keys, volume, on/off, and with extra access what is playing. See [TV control](#tv-control) |
| **Screen** | switch | turns the screen on and off (app ≥ 0.7.0). See [Screen on/off](#screen-onoff) |
| **Screen** | camera | a picture of the screen, only when switched on. See [A picture of the screen](#a-picture-of-the-screen) |
| **Notification** | notify | the TV as a target of `notify.send_message`, text only, with the TV's defaults |
| **Default position** | select | the same setting as in the options |
| **Dismiss popup** | button | removes every popup |
| **Permission screen** | button | PiPup's own permission overview on the TV (app ≥ 0.8.0) |
| **Fix self-update permission** | button | the "install unknown apps" screen on the TV (app ≥ 0.11.1) |
| **Sync** | button | reads the TV's state now and sends the webhook again, for example after a reinstall of the app |
| **Reload** | button | reloads this TV's entry. It does not load new code: after updating ha-pipup itself Home Assistant needs a restart |
| **PiPup app** | update | see [App updates](#app-updates) |
| **Automatic updates** | switch | see [Automatic updates](#automatic-updates) |

Each overlay is a device of its own, see [Overlays](#overlays).

<a id="actions"></a>

## ⚡ Actions

### `pipup.show`

Shows a popup on the TVs in the target. Every field is optional.

**📝 Text and time**

| Field | What it does |
|---|---|
| `title`, `message` | the text |
| `duration` | seconds; `0` = until dismissed or replaced |
| `popup_id` | the popup's name. Sending the same id and content again only extends the time and a stream keeps playing; other content redraws the popup in place. See [Several popups at once](#several-popups-at-once) |
| `show_progress` | a bar that counts the duration down (app ≥ 0.3.0) |
| `clock` | a running time for `{clock}` in the title or message (app ≥ 1.1.0): `seconds` (the time now), `running` (`true` counts on, `false` stops) and optionally `max_ahead` (0–60, default 6). The TV counts every second between your updates, at most `max_ahead` past the last one. See [the workout example](#workout-banner-with-a-clock-that-ticks-on-the-tv) |

**📷 Pictures, video and cameras** — one of these per popup. For live cameras see [Camera popups](#camera-popups).

| Field | What it does |
|---|---|
| `camera_entity` | a Home Assistant camera, no URLs needed; its snapshot is shown until the stream starts |
| `camera_mode` | how: `mjpeg` (default, no sound), `stream` (HLS, a few seconds behind; app ≥ 0.16.0 shows it over video that is already playing, older apps can freeze it) or `snapshot` |
| `whep_url` | a WebRTC stream from a WHEP endpoint such as go2rtc (app ≥ 0.25.0; an older app gives an error) |
| `grid` | up to nine WHEP streams, with `grid_columns`, `grid_fullscreen` and `grid_labels` (app ≥ 0.29.0). See [Camera wall](#camera-wall) |
| `video_url` | RTSP, HLS or MP4 |
| `image_url` | one still image. Not for MJPEG: use `web_url` for that |
| `web_url` | a web page, with JavaScript and autoplay |
| `poster_url` | a still shown over a `video_url`, `web_url` or `whep_url` stream until its first frame (app ≥ 0.17.0) |
| `poster_mode` | how the poster fills the area without changing its size: `fit` (whole image), `fill` (cropped), `stretch` or `center` (app ≥ 1.0.0). Left out, the poster gives the area its shape. Use `fit` for a 4:3 snapshot over a 16:9 stream |
| `media_width`, `media_height` | px. For video the height counts until the first frame (app ≥ 0.28.0), and only when given in the call |
| `muted` | default `true`: sound in a popup can freeze the picture on some TVs |
| `buffer_ms` | 100–10000, for `video_url` and `camera_mode: stream`: start after this much buffer, so RTSP runs about 1 s behind instead of 3–4 s (app ≥ 0.31.0) |
| `software_decoder` | `true` decodes `video_url` and `camera_mode: stream` in software, `false` in the TV's hardware (app ≥ 0.17.2). Left out, the TV's *Video decoder* option decides. Software helps a TV whose hardware decoder is busy (Live TV) or freezes, but costs CPU: use a substream |

**📐 Place and size**

| Field | What it does |
|---|---|
| `position` | `top_left`, `top_center`, `top_right`, `center_left`, `center`, `center_right`, `bottom_left`, `bottom_center`, `bottom_right`. Top and bottom center need app ≥ 0.22.0, left and right center ≥ 0.26.0; an older app gives an error |
| `stack` | `vertical` or `horizontal`: line up with the other stacking popups at the same position instead of covering them (app ≥ 0.27.0); the rest move up when one closes. `none` overrides the TV's default. Not for `center` |
| `bring_to_front` | redraw a popup that is already up on top of the others (app ≥ 0.24.0) |
| `popup_width` | a fixed width in px, padding included; the text wraps (app ≥ 1.1.0). Media keeps its own size, so give at least that width. `0` = follow the content |
| `padding` | px around the content; 20 is the classic look, 0 nearly borderless (app ≥ 0.19.1) |
| `fullscreen` | cover the whole screen, system bars included (app ≥ 0.29.1). Only matters on tablets and panels |
| `touch` | `false` lets touches through to the app behind the popup, for tablets and panels. On Android 12+ the popup is then slightly see-through. Unset, a popup takes them (Android 8+). A popup with buttons always takes them (app ≥ 1.6.0-beta.1) |

**🎨 Look**

| Field | What it does |
|---|---|
| `title_color`, `message_color`, `background_color` | `#RRGGBB` or `#AARRGGBB` |
| `title_size`, `message_size` | text size, 6–96 |
| `icon`, `icon_position`, `icon_width` | an image (URL) beside the text, `left` or `right`, width in px (app ≥ 0.13.0). A `/local/` URL of Home Assistant works |
| `urgency` | `info`, `warning` or `critical`: a blue, orange or red border (app ≥ 0.3.0) |
| `border_color`, `border_width`, `corner_radius` | your own frame, px (app ≥ 0.7.0). Each overrides its part of `urgency`: `critical` with `border_width: 2` is a thin red border, `border_width: 0` removes it |
| `opacity` | 0–1 for the whole popup (app ≥ 0.24.0) |
| `transparent` | `web_url` only: a page with `html, body { background: transparent }` floats over the picture (app ≥ 0.24.0) |
| `animation` | `fade`, `slide_left`, `slide_right`, `slide_top`, `slide_bottom` or `none` (app ≥ 0.19.0); reversed when the time is up |
| `live_badge`, `live_badge_color`, `live_badge_position` | a "Live" pill once the stream plays (app ≥ 0.28.0) |
| `media_full_bleed` | the picture runs to the edges of the popup (app ≥ 0.28.0) |
| `dismiss_screensaver` | end the screensaver first (app ≥ 0.18.0), default on. `false` leaves it on, and the popup may stay invisible |

**🔊 Sound and speech**

| Field | What it does |
|---|---|
| `tts`, `tts_language` | a text the TV speaks, and its language such as `nl-NL` (app ≥ 0.2.5) |
| `sound`, `sound_volume` | `default` for the built-in chime or a URL, and 0–1 (app ≥ 0.18.0). Played when the popup is new, not when it is updated. An empty `sound` skips the TV's default once |

Both open an audio path; some Fire TVs then renegotiate HDMI audio for a moment.

**🔘 Buttons** (app ≥ 0.3.0)

| Field | What it does |
|---|---|
| `buttons` | one to six, each with an `id` and a `label`, and optionally `keep_open`. **OK** on the remote presses, **BACK** closes the popup. A press fires [`pipup_button`](#pipup_button). More than three go on several rows (app ≥ 1.2.0) |
| `buttons_keep_open` | a press leaves the popup and its live picture up (app ≥ 1.2.0); the button turns green for half a second. A button's own `keep_open: false` still closes it. An older app closes the popup on every press |
| `buttons_inline` | the buttons beside the text instead of below it (app ≥ 0.28.0) |
| `button_size` | text size in sp, the padding scales along (app ≥ 0.19.0) |
| `button_color`, `button_focus_color`, `button_text_color`, `button_border_color`, `button_corner_radius` | the look of the buttons (app ≥ 0.28.0) |

A popup **with** buttons takes the remote's focus as long as it is up, so give it a `duration`.

#### Several popups at once

Each `popup_id` is its own popup (app ≥ 0.24.0), so a doorbell popup opens beside an overlay instead of replacing
it. Popups without an id share one place and replace each other. Popups at the same position cover each other,
unless they have `stack`.

### `pipup.dismiss`

| Field | What it does |
|---|---|
| `popup_id` | removes the popup with this id. Left out: removes only the popup that was shown **without** an id |
| `all` | `true` removes every popup |

Without a match nothing happens and nothing reports an error, so a `duration: 0` popup stays up when the id is
missing.

### Other actions

| Action | Fields | What it does |
|---|---|---|
| `pipup.launch_app` | `package`, `uri`, `wake` (default on), and `click`, `wait`, `method` | starts an app or opens a deep link, and optionally presses a button in it (app ≥ 0.29.0). See [TV control](#tv-control) |
| `pipup.send_key` | `key` | a key of the remote (app ≥ 0.29.0). See [The remote's other buttons](#the-remotes-other-buttons) |
| `pipup.click` | `package`, `id`, `wait`, `method` | presses a button in an app you allowed (app ≥ 1.0.0). See [Press a button in an app](#press-a-button-in-an-app-click) |
| `pipup.seek` | `position` **or** `offset` in seconds, and optionally `package` | jumps in what is playing (app ≥ 1.0.0). See [What is playing](#what-is-playing-and-seek) |
| `pipup.sync` | | reads the TV's state now and sends the webhook again |
| `pipup.fix_permission` | `permission`: `app` (the overview, default), `next` (the first missing one), `overlay`, `install`, `admin` or `accessibility` | puts that permission screen on the TV (app ≥ 0.8.0). See [Permissions on the TV](#permissions-on-the-tv) |

<a id="events"></a>

## 🔔 Events

### `pipup_button`

Someone pressed a button on a popup. Nothing to set up: the integration registers a local webhook for it.

| Field | Content |
|---|---|
| `button`, `label` | the button's `id` and text |
| `popup_id` | the popup it was on |
| `device_id` | the **app's own** id of the TV, as in the diagnostics download under `state` → `id`. Not Home Assistant's device id |
| `device_name` | the TV's name |

### `pipup_event`

Something changed on a TV (app ≥ 0.24.0). The app pushes it, so the entities follow within milliseconds; a poll
every 60 s remains for a TV that drops off the network. The TV must be able to reach Home Assistant's internal
URL (Settings → System → Network).

| Field | Content |
|---|---|
| `event` | `popup_shown`, `popup_replaced`, `popup_removed`, `screen_on`, `screen_off`, `foreground` (another app in front), `media` (what is playing changed), `volume_changed`, `control` (after a launch, key or volume call), `watch` (a [watched TV value](#tv-values-as-sensors) changed), `permissions`, `settings`, `started` |
| `reason` | for `popup_removed`: `expired`, `cancelled`, `button`, `back`, `watchdog` or `web_page_crashed` |
| `popup_id`, `popup_ids` | the popup on top now, and all that are up |
| `shown_id`, `removed_id`, `replaced_id` | the popup the event is about |
| `key`, `old`, `new` | only for `watch`: the entry of the list, its value before and now |
| `device_id` | **Home Assistant's** device id |
| `pipup_id` | the app's own id: the same value as `device_id` in `pipup_button` |
| `device_name` | the TV's name |

```yaml
triggers:
  - trigger: event
    event_type: pipup_event
    event_data:
      event: popup_removed
      removed_id: doorbell      # in the action: {{ trigger.event.data.reason }}
```

For most automations a state trigger on an [entity](#entities) is simpler.

<a id="camera-popups"></a>

## 📷 Camera popups

<a id="which-camera-route"></a>

### 🧭 Which camera route?

For live camera popups (doorbell, motion) the recommendation is **`whep_url` + `poster_url`**
(app ≥ 0.25.0), with go2rtc as the source:

```yaml
whep_url: "http://<go2rtc>:1984/api/webrtc?src=<camera>"
poster_url: "http://<frigate>:5000/api/<camera>/latest.jpg"   # still on screen at once
```

Measured on a Fire TV, first live frame: `whep_url` 2.3–2.5 s on average, go2rtc's player page in
`web_url` 3.4–6.4 s, Frigate MJPEG (`web_url` → `/api/<camera>?fps=5`) 0.9 s. MJPEG starts fastest but
runs at detect fps and 2–3 s behind reality; WHEP is full frame rate and under a second behind. With
the poster the popup shows a picture at once either way. `camera_entity` (no go2rtc needed) is the
fallback. Full table and the reasoning: the
[app README](https://github.com/mhoogenbosch/PiPup#which-stream-should-a-camera-popup-use).

**Poster shows, video never comes, on one TV only?** Some Android TV boxes (a Nokia 8010 here) have a
256 KB UDP receive buffer, and WebRTC delivers each keyframe as one burst. Keyframes above ~220 KB
(a 5–6 Mbit/s main stream at 1 s keyframe interval) then never decode on that box, while a Fire TV
plays them fine. Lower the camera's main-stream bitrate until its keyframes fit, or point that TV at
the sub-stream; how to measure is in the
[app README](https://github.com/mhoogenbosch/PiPup#keep-the-cameras-keyframes-under-the-tvs-udp-buffer).

**Talking back (intercom, doorbell) over RTSP?** `video_url` (or a camera stream) plays through ExoPlayer,
which buffers 2.5 s before it starts, so the popup runs 3–4 s behind the camera. `buffer_ms: 150` to `300`
(app ≥ 0.31.0, ha-pipup ≥ 1.31.0) brings that to about 1–2 s, with clean audio where the WebView's WebRTC
audio crackles on some boxes (PiPup #79). Meant for RTSP; with HLS the playlist sets the delay.

<a id="camera-wall"></a>

### 🎥 Camera wall

`grid` (app ≥ 0.29.0) puts up to nine WHEP streams in one popup. Each tile is a WHEP URL, or a
mapping with `whep_url`, `label` and `poster_url`. `media_width`/`media_height` size the whole grid
(default 1280×720); `grid_fullscreen: true` fills the screen, centred and edge to edge unless you give
a `position` or `padding` yourself. `grid_columns` overrides the automatic layout (2 columns up to four
tiles, 3 above) and `grid_labels: false` hides the captions.

`fullscreen: true` (app ≥ 0.29.1) works on any popup: the window covers the whole screen, status and
navigation bars included, with the popup centred. On a TV that looks the same as before; on a device
with system bars (a tablet, an intercom panel) it is what lets a screen-sized page reach the edges.
`grid_fullscreen` sets it for you.

```yaml
- action: pipup.show
  target:
    entity_id: binary_sensor.pipup_living_room_popup
  data:
    popup_id: camera_wall
    duration: 120
    grid_fullscreen: true
    grid:
      - whep_url: http://192.168.1.20:1984/api/webrtc?src=doorbell
        label: Front door
        poster_url: http://192.168.1.20:5000/api/doorbell/latest.jpg
      - whep_url: http://192.168.1.20:1984/api/webrtc?src=driveway
        label: Driveway
      - whep_url: http://192.168.1.20:1984/api/webrtc?src=garden
        label: Garden
      - whep_url: http://192.168.1.20:1984/api/webrtc?src=shed
        label: Shed
```

All tiles must come from the same go2rtc as the first one (go2rtc sends no CORS headers by default).
Every tile is decoded on the TV, so on a small stick use the cameras' substreams. Close the wall with
`pipup.dismiss` and the same `popup_id`.

<a id="tv-control"></a>

## 🎮 TV control

With app ≥ 0.29.0 every TV gets a **media player** entity, and the actions `pipup.launch_app` and
`pipup.send_key`. Nothing to grant: it uses the same "display over other apps"
permission popups already need.

| | How |
|---|---|
| Start an app | `media_player.select_source` with the app's name (the source list is the installed TV apps), or `pipup.launch_app` with `package` |
| Open a link | `pipup.launch_app` with `uri` (and optionally `package` to force the app) |
| Play/pause, next, … | the media player's transport buttons, or `pipup.send_key` |
| Home / back | `pipup.send_key` — through the app with its accessibility service (`install.sh --accessibility`), otherwise over ADB (2.1.0) |
| D-pad, OK, menu, … | `pipup.send_key` (2.1.0) — see [The remote's other buttons](#the-remotes-other-buttons) |
| Volume | the media player's volume slider, up/down and mute |
| On / off | the media player's power button (off needs the screen-off route, as for the Screen switch, or the sleep key over ADB, 2.1.0) |

```yaml
- action: pipup.launch_app
  target:
    entity_id: media_player.pipup_living_room
  data:
    uri: https://www.youtube.com/watch?v=dQw4w9WgXcQ
- action: pipup.send_key
  target:
    entity_id: media_player.pipup_living_room
  data:
    key: play_pause
```

What it cannot do without the ADB grants below: without [the app in front](#the-app-in-front-and-a-picture-of-the-screen)
PiPup does not see which app is on screen, and without media session access it does not see what is
playing. The media player's state is then the screen (on/off), its **source** is only the app PiPup
itself started last, and **play/pause** sends the toggle key because PiPup does not know which of the two applies. On a
box whose volume belongs to the TV set or amplifier over HDMI-CEC (`volume_fixed: true`) the slider is
hidden; up/down and mute are passed on.

**How play/pause reaches the app** (2.0.0, PiPup #83). With media session access (below) the app sends
play, pause, stop, next and previous **straight to the media session** of the app that plays (its transport controls). Without that, the app hands Android a media-button event, which
some apps ignore: Plex did on a TCL. A TV without a session but with a tested ADB setup (*Advanced
install*: install method ADB, media access or a click list) then gets the key **over ADB**, pressed in the
app on screen as the remote does. `pipup.send_key` takes the same route for media keys.

<a id="screen-onoff"></a>

### 🌙 Screen on/off

The **Screen** switch needs app ≥ 0.7.0. Turning the TV *on* works out of the box. Turning it *off*
is something no sideloaded app may do on its own, so grant one of the two routes once per TV — the
installer script in the PiPup release does this with `--power`:

```bash
adb shell dpm set-active-admin nl.rogro82.pipup/.AdminReceiver
```

Devices without the device-admin feature (a fair number of Android TV boxes; `dpm` still prints
`Success` there while registering nothing) use the accessibility fallback instead — see the
[PiPup readme](https://github.com/mhoogenbosch/PiPup#screen-onoff). The switch reports which route
is active in its `sleep_method` attribute, and `turn_off` on a TV without any route raises an error
naming the fix rather than failing silently.

Because the app derives the screen state from `PowerManager.isInteractive`, which lags a poll behind
a fresh wake, the switch trusts its own last command for up to 20 seconds and schedules an extra
refresh — so it does not visibly bounce back after you flip it.

<a id="the-remotes-other-buttons"></a>

### 🔘 The remote's other buttons

<a id="the-remotes-other-buttons-210"></a>

`pipup.send_key` also takes the remote's other buttons (PiPup #95): `up`, `down`, `left`, `right`, `ok`
(also `center` or `select`), `menu`, `power`, `sleep`, `wakeup`, `volume_up`, `volume_down`, `mute`,
`channel_up`, `channel_down`, `info`, `guide`, `settings`, `close_dialogs`, `screensaver`, and **any Android key name**
such as `KEYCODE_TV_INPUT` (exactly capitals, digits and underscores). An app cannot press most of these
keys itself (that needs a system permission), so:

| Key | How it is sent |
|---|---|
| `up` `down` `left` `right` `ok` | the app, on Android 13 or newer with its accessibility service (app ≥ 1.1.0); else over ADB |
| `home` `back` | the app with its accessibility service; else over ADB |
| `volume_up` `volume_down` `mute` | the app's volume control (no ADB needed) |
| `wakeup` | the app (app ≥ 1.1.0): the screen on and the screensaver ended, **nothing else pressed**, and nothing at all when the screen is on already. When the screen stays off: `KEYCODE_WAKEUP` over ADB, and once more after 2 s if it is still dark (2.1.0) |
| `close_dialogs` | the app up to Android 11; from Android 12 only over ADB (`am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS`), since Android refuses it to apps |
| `screensaver` | over ADB (2.1.0): starts the screensaver (`am start -n com.android.systemui/.Somnambulator`), which an app cannot. A TV without that screen gives an error |
| everything else, `KEYCODE_*` | over ADB |

**A media key no session took** (2.1.0, app ≥ 1.1.0). The app now says whether a media session
took play, pause and the other media keys (`session: false` in the answer). When none did, for example
Plex on a SHIELD, which publishes no session, ha-pipup presses the key over ADB on a TV with a tested ADB
setup, and otherwise logs a warning instead of a quiet success. `media_seek` and `pipup.seek` fail with
*no media session plays* there, instead of seeking another app.

"Over ADB" needs a tested ADB setup on that TV: install method ADB under *Advanced install*, or one of
its ADB switches. Without it the action fails with a hint, rather than making the TV ask *Allow
debugging?* in front of whoever is watching.

Since 2.1.0 the keys share one ADB connection per TV, kept open for 5 minutes after the last key, so a series of D-pad presses does not set up a new connection (1–5 s) for every key. A connection the TV
dropped in the meantime (standby) is replaced at the next key, within the same call. Installing still
uses a connection of its own.

```yaml
- action: pipup.send_key
  target:
    entity_id: media_player.pipup_living_room
  data:
    key: KEYCODE_TV_INPUT
```

**Turn off with the sleep key over ADB** (*Advanced install*, 2.1.0). The app turns the screen off with
Android's device-admin lock. On some TVs (TCL) that is a deep sleep that only the physical remote wakes
from. With this switch on, the media player's off and the Screen switch send `KEYCODE_SLEEP` over ADB,
as the remote's power button does. Saving refuses it on a TV without a tested ADB setup.

**More about what is playing** (app ≥ 1.1.0). When the app's media session reports them, the media
player shows `media_subtitle`, `media_description`, `media_album_artist`, `media_disc_number` and
`media_track_number` as attributes, as the app reports them. Apps use these differently (a series in the
subtitle, the season and episode as disc and track number); they are not yet mapped to series, season
and episode.

<a id="what-is-playing-and-seek"></a>

### 🎬 What is playing, and seek

<a id="what-is-playing-seek-and-click-app--100"></a>

Two optional grants (PiPup #83), each given once. Set them in the integration's options under
[**Advanced install**](#advanced-install) (the same ADB connection as the ADB install; saving applies them), with the app's
installer (`install.sh --media --click com.plexapp.android <tv-ip>`; `--no-click` switches clicking off
again), or by hand with the commands below. Access to what is playing can also be given on the TV itself:
see [Permissions on the TV](#permissions-on-the-tv).

**What is playing (media session access).** The app reads the active media session of any app (Plex,
Netflix, YouTube, Spotify, …). The media player then shows **playing / paused / buffering / idle**, the
title, artist, album, position and duration, `app_id` (the package) and `app_name`, and gets a **seek
bar**. The grant is a notification-listener grant, because Android hands out media sessions only to
notification listeners; PiPup's listener reads no notifications. Android ignores the grant on **low-RAM
devices** (some Fire TV sticks); the media player's `media_access` attribute then says `low_ram`.
When nothing plays, the attribute `media_reason` (2.1.0, app ≥ 1.1.0) says why: `no_session`
(no app has a session), `no_session_in_front` (the app on screen has none, as Plex on a TCL and a SHIELD)
or `stopped`.
The media player also shows the session's **artwork** as its picture (cover, poster
or the app's icon, whatever the app publishes; ha-pipup #61) and its transport buttons go to that session.

```sh
adb shell cmd notification allow_listener nl.rogro82.pipup/nl.rogro82.pipup.MediaListenerService
# withdraw:
adb shell cmd notification disallow_listener nl.rogro82.pipup/nl.rogro82.pipup.MediaListenerService
```

```yaml
- action: pipup.seek          # or media_player.media_seek with an absolute position
  target:
    entity_id: media_player.pipup_living_room
  data:
    offset: -10               # back ten seconds; or position: 2472 (seconds from the start)
```

<a id="press-a-button-in-an-app-click"></a>

### 👆 Press a button in an app (click)

A separate accessibility service, **PiPup control**, presses a view
by its resource ID or Compose test tag — for example Plex's Watch/Resume button, `action-button-watch`,
which Plex's deep links open but never press. It is **off by default**, and the screen-off accessibility
service stays as it was (it reads nothing). PiPup control only acts for the apps on its list, looks at
the screen only while a click call runs and only when that app is in front, and never returns anything
from the screen — only whether the click happened. The list can only be set over ADB, never over the
app's HTTP port, so nothing on the network can widen it. In the options: **Apps PiPup may press buttons
in** (comma-separated packages; empty switches the service off). By hand:

```sh
# the list (empty string = clear it); answers result=1 and the list now in use
adb shell am broadcast -f 0x20 -n nl.rogro82.pipup/.ControlConfigReceiver \
    -a nl.rogro82.pipup.SET_CLICK_PACKAGES --es packages "com.plexapp.android"
# the service: add it to what is already enabled (keep the existing entries, ':'-separated)
adb shell settings get --user 0 secure enabled_accessibility_services
adb shell settings put --user 0 secure enabled_accessibility_services \
    "<existing>:nl.rogro82.pipup/nl.rogro82.pipup.PiPupControlService"
adb shell settings put --user 0 secure accessibility_enabled 1
```

Find an ID with `adb shell uiautomator dump /sdcard/ui.xml && adb shell cat /sdcard/ui.xml`: it is the
`resource-id` (a bare name such as `action-button-watch`, or `package:id/name`).

```yaml
- action: pipup.launch_app    # open the title and press Play in one call
  target:
    entity_id: media_player.pipup_living_room
  data:
    uri: plex://libraries/<serverId>/movie/x/<ratingKey>
    package: com.plexapp.android
    click: action-button-watch
    method: ok                # Plex ignores the accessibility click; focus + OK starts it
    wait: 30                  # seconds to wait for the button (max 30)
- action: pipup.click         # or press something on the screen that is already up
  target:
    entity_id: media_player.pipup_living_room
  data:
    package: com.plexapp.android
    id: action-button-watchFromStart
    method: ok
    wait: 5
  response_variable: pressed  # optional: per TV ok, message, method and changed
```

**`method`**: `click` (the default) is an accessibility click, which works in apps
built with Android views or Jetpack Compose. For apps whose buttons accept the click and then do nothing,
such as **Plex** (React Native), there are two others:

- **`ok`**: gives the view the focus and presses OK, as the remote does.
  Works on any TV. Android 13+ lets the app press OK; below that only ADB can, so ha-pipup sends
  `KEYCODE_DPAD_CENTER` over ADB. That needs a tested ADB setup on that TV (*Advanced install*: install
  method ADB, media access or a click list). Nothing is pressed when the view does not take the focus.
- **`tap`**: a short touch on the centre of the view. **Only on devices with touch input**: Android drops a
  tap from an app on Android 11 without a touchscreen and on Android 12+ without `faketouch`, which is
  most TVs (the app then answers 501 and says why). Fire OS 7
  (Android 9) and other Android 7–10 devices do deliver it.

When you come from an app test release (0.32 or 0.33) with clicking on, save the click list in the options once more (or run
`install.sh --click` again): Android keeps the control service of the old version until it is switched off
and on, and saving does that. An ADB install by the integration does it by itself.

**`changed`**: with `response_variable`, `pipup.click` and `pipup.launch_app` return each TV's answer under
`tvs`, keyed by the TV's name. After a press the app watches the view for up to 1.5 s: `changed: true`
when it left the screen, moved, or its app left the front (a player opened), `false` when nothing happened
to it. A hint, not proof: a button that only changes its own label reads as `false`.

The app answers **403** for an app that is not on the list, **404** when the view did not appear within
`wait` (the message says whether the app was not in front or the view was missing) and **501** when PiPup
control is off, or for a tap: when this device cannot tap or may not yet (see above); the action shows that message. To check the set-up: the media player's attributes
`media_access`, `click_service` and `click_packages`.

<a id="the-app-in-front-and-a-picture-of-the-screen"></a>

### 🖼️ The app in front and a picture of the screen

<a id="the-app-in-front-and-a-picture-of-the-screen-app--100"></a>

Two more options under *Configure* → [**Advanced install**](#advanced-install), both off by default. App ≥ 1.0.0.

**The app in front (usage access).** The app then reports which app is on screen, also when nothing
plays: the launcher, a menu, an app without a media session. On the media player:

- `source` is the app in front. Without this option it is the app PiPup launched last, which is wrong as
  soon as someone picks another app with the remote.
- `app_id` and `app_name` are the app that holds the media session, and the app in front when no session
  is active.

That makes automations on "which app is open" possible without the Android Debug Bridge integration.
While the screen is on, the app notices another app within about 5 seconds and pushes it at once, as a
`pipup_event` with `event: foreground`; `source` changes with it, so no polling is needed:

```yaml
triggers:
  - trigger: state
    entity_id: media_player.living_room_tv   # the PiPup media player
    attribute: source
actions:
  - action: logbook.log
    data:
      name: TV
      message: "now shows {{ trigger.to_state.attributes.source }}"
```

The app reads package names and times only, nothing of what is on the screen. It reports the app, not
which screen (activity) of that app is open. Usage access can also be given on the TV itself (app ≥ 1.5.0,
see [Permissions on the TV](#permissions-on-the-tv)), or by hand:
`adb shell appops set --user 0 nl.rogro82.pipup GET_USAGE_STATS allow`, or `install.sh --apps`.

**Watch Next** (2.1.0, app ≥ 1.1.0, PiPup #95). Some apps publish no media session, Plex on a
TCL and a SHIELD among them, so the media player cannot say what they play. Many put what you watch on
the launcher's *Continue watching / Up next* row. With **Watch Next (TV listings)** switched on (it needs
*The app in front* as well), the media player then shows that app's latest tile: the episode as
`media_title`, the show as `media_series_title`, `media_season`, `media_episode`, the duration and the
poster as its picture. It is what the app last wrote to the row, not a live player state: there is no
play/pause state, and the attribute `watch_next_saved_position` is the position the app saved
(`watch_next_engaged_at` says when). Saving grants `READ_TV_LISTINGS` over ADB. Fire OS has no such row.

#### A picture of the screen

*A picture of the screen* adds a **Screen** camera with what is on the TV, and makes the screen the
media player's picture while nothing with artwork plays (the launcher, live TV, a menu). Needs
**Android 11 or newer** on the TV.

- Saving makes a token, sends it to the app over ADB and switches on PiPup's control service, which takes
  the picture. The app answers only a request that carries the token; nothing on the network can switch
  the screenshot on or read the token back. Home Assistant keeps the token in the config entry; it is
  left out of diagnostics.
- One picture per request, nothing is kept on the TV. The media player's picture is renewed at most every
  30 seconds; the camera whenever something asks for it.
- No picture while the screen is off. Protected video (Netflix, Prime Video, …) comes out black, as with
  the Android Debug Bridge integration.
- Switching it off clears the token on the TV. Switching it on again makes a new one.
- With your own token from `install.sh --screen` Home Assistant has no picture: let Home Assistant set
  the token, which replaces the other one.

It shows what is on the screen to anyone who can use the camera in Home Assistant, and the token and the
picture travel over plain HTTP between Home Assistant and the TV. Leave it off on a TV where that matters.

<a id="tv-values-as-sensors"></a>

### 📟 TV values as sensors

A TV keeps things in Android system properties and settings keys that no other integration shows, such as the HDMI
input or the antenna channel. PiPup can follow the ones you choose, with an app that has `watch` in `/state`.
Fill in **Watched TV values** under *Advanced install*:

```
prop:sys.tcl.inputid,system:recent_play_channel_id
```

This example is for a TCL Google TV (Android 12). An entry is `prop:<system property>`, or `system:`, `secure:` or
`global:<settings key>`, at most 32. Which ones a TV has differs per brand: `adb shell getprop` and
`adb shell settings list system` show them.

- Each entry becomes a diagnostic sensor on the TV, and every change arrives by push. It also fires
  [`pipup_event`](#pipup_event) with `event: watch`.
- A sensor stays *unknown* when the value is not set, or when the TV does not let an app read it.
- PiPup shows the values without a login to anyone on your network. That is why the list goes over ADB, and why
  nothing is followed until you fill it in.
- Saving sends the list only when the field changed. After a reinstall of the app, which clears its list, or to
  clear one set by hand: change the field, save, and change it back.

<a id="overlays"></a>

## 🪟 Overlays

An overlay is a web page pinned over the TV picture, switched from a dashboard. A TV can have
several (an agenda column, a score strip).

1. **Configure** the TV entry and fill **Overlay pages**, one line each: `Name | URL`.
2. **Add overlay** on the integration page and give it a name. Its popup id is the name as a slug,
   fixed at creation.
3. The overlay's device has a **Show** switch, its settings as entities, and a **Status** sensor.

The Show switch follows the TV: if the overlay times out or someone closes it, the TV pushes that
and the switch goes off. Status says which. With app 0.24.0 or newer other popups open beside the
overlay and leave it on; with an older app another popup replaces it. Change a setting while the
overlay is up and it is redrawn after 1 s, in its place in the stack, or on top of the other
popups with **Redraw on top** on.

A see-through page needs `html, body { background: transparent }` and the **Transparent** switch
on; **Page opacity** fades the whole popup instead.

The settings of an overlay, each an entity on its device:

| Setting | Choices |
|---|---|
| **Page**, **Custom URL** | a page from the TV's *Overlay pages*, or `Custom URL` with the address in that field |
| **Layout** | *Column right*, *Column left*, *Corner small*, *Corner large* or *Strip bottom* set the size and position at once; *Custom* leaves them to you |
| **Position**, **Width**, **Height** | where and how large, in px |
| **Duration** | minutes, 0 = until switched off |
| **Title** | optional text above the page |
| **Padding**, **Corner radius**, **Border width**, **Border color** | the frame, in px and `#RRGGBB` |
| **Background color**, **Background opacity**, **Page opacity**, **Transparent** | how much of the TV picture shows through |
| **Animation**, **Sound**, **Muted** | how it opens, a chime, and the sound of the page itself |
| **Takes touches** | off = touches go to the app behind the overlay, for tablets and panels; on Android 12+ it is then slightly see-through (app ≥ 1.6.0-beta.1) |
| **Redraw on top** | where a changed overlay comes back |

<a id="blueprints"></a>

## 🧩 Blueprints

Two blueprints ship with the integration. Import them with the buttons, or paste the URL under
*Settings → Automations & scenes → Blueprints → Import blueprint*.

### Info card on the TV (script)

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmhoogenbosch%2Fha-pipup%2Fblob%2Fmain%2Fblueprints%2Fscript%2Fpipup_info_card.yaml)

One script with the look of your info cards set once — TVs, position, default duration, stacking,
chime, countdown bar. Call it with just the text that changes: `title`, `message`, and optionally
`icon` (a full image URL), `urgency` (info/warning/critical), `duration` and `card_id` (the same id
replaces a card that is still up instead of adding a second one). The examples below call it as
`script.tv_info_card`.

The weather when someone turns on the TV:

```yaml
triggers:
  - trigger: state
    entity_id: switch.pipup_living_room_screen
    to: "on"
actions:
  - action: script.tv_info_card
    data:
      card_id: weather
      title: Weather
      message: >-
        {{ state_attr('weather.home', 'temperature') }} °C,
        {{ states('weather.home') | replace('-', ' ') }}
```

Today's calendar in the morning:

```yaml
triggers:
  - trigger: time
    at: "07:30:00"
actions:
  - action: calendar.get_events
    target:
      entity_id: calendar.family
    data:
      duration: {hours: 16}
    response_variable: agenda
  - if: "{{ agenda['calendar.family'].events | count > 0 }}"
    then:
      - action: script.tv_info_card
        data:
          card_id: agenda
          title: Today
          duration: 45
          message: >-
            {% for e in agenda['calendar.family'].events %}
            {{ as_timestamp(e.start) | timestamp_custom('%H:%M') if 'T' in e.start else 'All day' }}
            · {{ e.summary }}
            {% endfor %}
```

### Appliance done (automation)

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmhoogenbosch%2Fha-pipup%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fpipup_appliance_done.yaml)

A card on the TVs when the washing machine, dryer or dishwasher has finished, from its power meter:
above *Running above* (default 10 W) for a couple of minutes marks it as running, then below *Done
below* (3 W) for *Done after* (5 min) shows the card. Give it a toggle helper (`input_boolean`) of its
own: that remembers "running" across a Home Assistant restart, and a 5-minute check catches a finish
whose quiet period was interrupted by one. Optional: only show the card when a TV screen is on.

<a id="examples"></a>

## 💡 Examples

Real-world recipes from the household this integration was built for. All popup styling
(position, colors, size) falls back to the per-device defaults, so the calls stay short.

### House-wide announcement ("dinner is ready") with TTS

One script pops a message on *every* TV — straight through games and headphone sessions —
and speaks it out loud (app ≥ 0.2.5). Unreachable/sleeping TVs are skipped silently.

```yaml
script:
  announce:
    alias: House announcement
    fields:
      message: {required: true}
    sequence:
      - action: pipup.show
        continue_on_error: true    # sleeping TVs must not abort the rest
        target:
          entity_id:
            - binary_sensor.pipup_living_room_popup
            - binary_sensor.pipup_kids_room_popup
            - binary_sensor.pipup_bedroom_popup
        data:
          popup_id: announce
          title: "📢 Announcement"
          message: "{{ message }}"
          duration: 15
          tts: "{{ message }}"
          tts_language: nl-NL
          muted: false
```

Wire it to a dashboard button with `tap_action` → `perform-action: script.announce`,
`data: {message: "Dinner is ready!"}` — add a `confirmation:` so nobody summons the
whole house by accident.

### Info popup with a templated message (energy summary)

The `message` field takes Jinja, so a "mini dashboard" is just a multi-line template.
With `show_progress: true` (app ≥ 0.3.0) the popup shows a countdown bar.

```yaml
action: pipup.show
target:
  entity_id: binary_sensor.pipup_living_room_popup
data:
  popup_id: energy
  duration: 25
  position: center
  title: "⚡ Energy & car"
  show_progress: true
  message: >-
    {% set net = states('sensor.grid_power') | int(0) %}
    ☀️ Solar: {{ states('sensor.pv_power') | int(0) }} W
    🏠 House: {{ states('sensor.house_power') | int(0) }} W
    🔌 Grid: {{ net | abs }} W {{ 'import' if net > 0 else 'export' }}
    🚗 Battery: {{ states('sensor.car_battery') | int(0) }}%
```

### Workout banner with a clock that ticks on the TV

Update the banner every 5 s from a `repeat` loop; `{clock}` still shows every second (app ≥ 1.1.0).
Send `running: false` the moment the treadmill stops: the clock stops at once. If the updates stop
(Home Assistant restarts), it stops by itself after `max_ahead` seconds.

```yaml
action: pipup.show
target:
  entity_id: binary_sensor.pipup_gym_tv_popup
data:
  popup_id: treadmill
  duration: 20
  position: top_right
  title: "🏃 {clock} · {{ states('sensor.treadmill_speed') }} km/h"
  clock:
    seconds: "{{ states('sensor.treadmill_elapsed_time') | int(0) }}"
    running: "{{ is_state('sensor.treadmill_status', 'running') }}"
```

### Doorbell popup with an "open the door" button

Buttons (app ≥ 0.3.0) are operated with the TV remote: **OK** activates, **BACK** dismisses.
A press fires the `pipup_button` event, so the acting automation can (and should) filter on
both the button id *and* the device id — only the intended TV can open the door.

```yaml
# 1) the doorbell automation shows the popup with a button
- action: pipup.show
  target:
    entity_id: binary_sensor.pipup_living_room_popup
  data:
    popup_id: doorbell
    duration: 45                 # finite: never leave an undismissable popup
    title: Front door
    tts: "Someone is at the door"
    whep_url: "http://go2rtc.local:1984/api/webrtc?src=doorbell"    # app >= 0.25.0
    poster_url: "http://frigate.local:5000/api/doorbell/latest.jpg"
    media_width: 720
    media_height: 540
    buttons:
      - id: unlock_front_door
        label: "🔓 Open the door"

# 2) a second automation acts on the press
triggers:
  - trigger: event
    event_type: pipup_button
    event_data:
      button: unlock_front_door
      device_id: "1d91b16a-…"    # the app's own id, not Home Assistant's: see Events
actions:
  - action: lock.open
    target:
      entity_id: lock.front_door
  - action: notify.mobile_app_phone   # audit trail
    data:
      message: "Front door opened via the living-room TV"
```

### Camera popup that stays open, with more buttons (app ≥ 1.2.0)

With `buttons_keep_open` a press fires `pipup_button` and the popup, with its live feed, stays on screen,
so you can switch several things and keep watching. Up to six buttons; the app puts more than three on
several rows. A button with `keep_open: false` still closes the popup, and so do BACK and `duration`.

```yaml
# 1) show the garden camera with four buttons
- action: pipup.show
  target:
    entity_id: binary_sensor.pipup_living_room_popup
  data:
    popup_id: garden
    duration: 120
    camera_entity: camera.garden
    buttons_keep_open: true
    buttons:
      - id: garden_lights
        label: "💡 Garden lights"
      - id: garage_door
        label: "🚗 Garage door"
      - id: canopy
        label: "⛱️ Canopy"
      - id: close
        label: "✕"
        keep_open: false

# 2) one automation acts on every press, as often as the buttons are pressed
triggers:
  - trigger: event
    event_type: pipup_button
    event_data:
      popup_id: garden
actions:
  - choose:
      - conditions: "{{ trigger.event.data.button == 'garden_lights' }}"
        sequence:
          - action: light.toggle
            target:
              entity_id: light.garden
      - conditions: "{{ trigger.event.data.button == 'garage_door' }}"
        sequence:
          - action: cover.toggle
            target:
              entity_id: cover.garage_door
      - conditions: "{{ trigger.event.data.button == 'canopy' }}"
        sequence:
          - action: light.toggle
            target:
              entity_id: light.canopy
```

### Calendar reminder 15 minutes ahead

```yaml
triggers:
  - trigger: calendar
    entity_id: calendar.family
    event: start
    offset: "-00:15:00"
conditions:
  - "{{ not trigger.calendar_event.all_day }}"   # all-day events would pop at 23:45
actions:
  - action: pipup.show
    target:
      entity_id: binary_sensor.pipup_living_room_popup
    data:
      popup_id: agenda
      duration: 30
      show_progress: true
      title: "📅 Up next ({{ trigger.calendar_event.start | as_timestamp | timestamp_custom('%H:%M') }})"
      message: "{{ trigger.calendar_event.summary }}"
```

### Show camera while there is motion

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.driveway_motion
    to: "on"
    id: motion_on
  - trigger: state
    entity_id: binary_sensor.driveway_motion
    to: "off"
    for: "00:00:15"
    id: motion_off
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: motion_on
        sequence:
          - action: pipup.show
            target:
              entity_id: binary_sensor.pipup_living_room_popup
            data:
              title: Motion on the driveway
              duration: 0            # until dismissed
              popup_id: driveway
              camera_entity: camera.driveway   # camera_mode defaults to mjpeg (safe next to live TV)
              # with go2rtc, faster and smoother (app >= 0.25.0), instead of camera_entity:
              # whep_url: "http://go2rtc.local:1984/api/webrtc?src=driveway"
              # poster_url: "http://frigate.local:5000/api/driveway/latest.jpg"
      - conditions:
          - condition: trigger
            id: motion_off
        sequence:
          - action: pipup.dismiss
            target:
              entity_id: binary_sensor.pipup_living_room_popup
            data:
              popup_id: driveway     # required: without it only a popup *without* id is removed
```

When you show indefinite (`duration: 0`) popups, make the automation `mode: queued` and put
`continue_on_error: true` on the pipup actions — with the default `mode: single` a dismiss that
fires while a show is still running is silently dropped, leaving the popup on screen.

### Doorbell: pause the TV and show the camera wall (app ≥ 0.29.0)

Whoever is watching gets the picture of every outside camera at once, and the film waits. The wall
closes by itself after two minutes (`duration`), so a restart or a missed second trigger cannot leave
it on screen.

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.doorbell_pressed
    to: "on"
    not_from: [unavailable, unknown]
actions:
  # pause, not play/pause: running this twice must not resume playback
  - action: media_player.media_pause
    continue_on_error: true
    target:
      entity_id: media_player.pipup_living_room
  - action: pipup.show
    continue_on_error: true
    target:
      entity_id: binary_sensor.pipup_living_room_popup
    data:
      popup_id: doorbell_wall
      duration: 120
      grid_fullscreen: true
      grid:
        - whep_url: http://go2rtc.local:1984/api/webrtc?src=doorbell
          label: Front door
          poster_url: http://frigate.local:5000/api/doorbell/latest.jpg
        - whep_url: http://go2rtc.local:1984/api/webrtc?src=driveway
          label: Driveway
          poster_url: http://frigate.local:5000/api/driveway/latest.jpg
        - whep_url: http://go2rtc.local:1984/api/webrtc?src=garden
          label: Garden
        - whep_url: http://go2rtc.local:1984/api/webrtc?src=side
          label: Side path
mode: single   # a second press within the same run adds nothing
```

The media key reaches the app that holds the media session; an app without one (some live-TV
apps) keeps playing. Point the tiles at substreams on a small streaming stick.

### Dashboard button: YouTube on the living-room TV at a fixed volume (app ≥ 0.29.0)

A script, so a dashboard button (`tap_action: perform-action`) or a voice command can call it. Starting
the app wakes a sleeping screen first.

```yaml
script:
  living_room_youtube:
    alias: YouTube on the living-room TV
    mode: single
    sequence:
      - action: media_player.select_source
        target:
          entity_id: media_player.pipup_living_room
        data:
          source: YouTube          # the app's name as in the media player's source list
      - action: media_player.volume_set
        target:
          entity_id: media_player.pipup_living_room
        data:
          volume_level: 0.3
```

For a specific video or playlist use `pipup.launch_app` with `uri:
https://www.youtube.com/watch?v=…` instead of `select_source`. On a box whose volume belongs to the TV
set (HDMI-CEC, `volume_fixed: true`) `volume_set` is not offered; use `volume_down`/`volume_up` there.

### Bedtime: pause the kids' TV with a card (app ≥ 0.29.0)

At 21:00 on school nights whatever plays on the kids' TV is paused, with a card that says why. It
only acts when the TV is actually on, and uses the [info card blueprint](#info-card-on-the-tv-script)
for the card.

```yaml
triggers:
  - trigger: time
    at: "21:00:00"
conditions:
  - condition: time
    weekday: [sun, mon, tue, wed, thu]
  - condition: not              # on, playing, paused or idle: all mean the screen is on
    conditions:
      - condition: state
        entity_id: media_player.pipup_kids_room
        state: ["off", unavailable, unknown]
actions:
  - action: media_player.media_pause
    target:
      entity_id: media_player.pipup_kids_room
  - action: script.tv_info_card
    data:
      card_id: bedtime
      title: Bedtime
      message: Time to brush your teeth. Sleep well!
      urgency: info
      duration: 60
mode: single
```

Without [media session access](#what-is-playing-and-seek) the player only says `on` while the screen is on;
with it you can test for `playing` and leave a TV alone that just shows its home screen. If a time trigger can be
missed (Home Assistant restarting at 21:00), add a `homeassistant: start` trigger with a time
condition between 21:00 and 21:15.

<a id="troubleshooting"></a>

## 🩺 Troubleshooting

- **"Another PiPup app answers on this device" while adding, or a repair about another PiPup app** — the TV runs the
  original PiPup or another version of it: see [Another PiPup app on the TV](#another-pipup-app-on-the-tv). Before
  2.3.0b1 the error said "runs the original PiPup without /state support".
- **Connectivity sensor off / popup & screen "unknown"** — the TV is off/asleep (FireTV sticks cut
  their network entirely in standby) or the PiPup service is not running. App ≥ 0.12.0 restarts the
  service by itself on boot, including a silent boot after a power cut; on older apps, open the app
  once after boot. Entities keep their last state on purpose; automate on the connectivity sensor's
  off→on edge.
- **Buttons don't react to the remote** — buttons require app ≥ 0.3.0; also note the popup takes
  input focus while buttons are visible (BACK gives control back to the TV app).
- **Camera stream does not play** — the TV must be able to reach your Home Assistant internal URL;
  check Settings → System → Network → Home Assistant URL. Snapshot mode (`camera_mode: snapshot`)
  works without any URL reachability.
- **Popup does not appear at all**, while the action reports no error — the overlay permission is missing;
  the **Permission problem** sensor is on. See [Permissions on the TV](#permissions-on-the-tv), or grant it
  over adb: `adb shell appops set --user 0 nl.rogro82.pipup SYSTEM_ALERT_WINDOW allow`.
- **The TV never asks *Allow USB debugging?*** — an earlier prompt that nobody answered can still be open behind
  another app, such as live TV, and Android skips new ones until then (logcat: `prompt currently pending, skipping`).
  Close the app in front, answer the old prompt, then try again; if there is still nothing, restart the TV.
- **A popup never goes away** — it was shown with `duration: 0` and a `popup_id`, and `pipup.dismiss` was
  called without that id. Pass the same `popup_id`, or `all: true`.
- **No `pipup_event`, entities follow only every 15 s** — the TV cannot reach Home Assistant's internal URL.
  Correct it (Settings → System → Network) and press **Sync**.
- **TV is online and ADB works, but PiPup is unreachable (TCL sets)** — the vendor guard froze the
  process: it is still listed by `ps` while port 7979 no longer answers. Restart PiPup by starting
  its **activity**, and automate it — see
  [Device notes: TCL Google TV](#device-notes-tcl-google-tv-needs-a-keep-alive-automation).
- **Every `pipup.show` fails with "No loaded PiPup devices in the action target"** — either the
  target is not a PiPup entity/device, or the config entry is not loaded (it stays in `setup_retry`
  when the TV was unreachable at startup). Reload the entry; the target itself may be perfectly
  fine. Any entity of the device works as a target, not just the popup sensor.
- **Reporting a problem** — attach the diagnostics download (device page → ⋮ → *Download diagnostics*). It has
  the options, the TV's last state and the app's own permission diagnosis; the webhook and the screenshot token
  are left out. It does show the TV's name and address and the URLs of your overlay pages.

<a id="device-notes-tcl-google-tv-needs-a-keep-alive-automation"></a>

## 📝 Device notes: TCL Google TV needs a keep-alive automation

On TCL Google TV sets, PiPup does not stay up by itself. TCL runs a vendor guard
(`com.tcl.guard`) that both **kills** and **freezes** background apps, so sooner or later the TV
ends up in a state where the process is still listed but the HTTP server no longer answers: this
integration then reports the device as unreachable and every `pipup.show` fails, even though the TV
is online and ADB works. See the
[app README](https://github.com/mhoogenbosch/PiPup#tcl-google-tvs-vendor-guard-kills-and-freezes-the-app)
for the mechanism, the required app-ops and how to recognise a frozen process.

**Start with the app's accessibility service.** A process with an enabled accessibility service sits
at `oom_score_adj` 100, out of the guard's reach, and the service has no screen at all. `install.sh`
turns it on by default on TCL (app ≥ 0.19.0), and the integration's ADB install keeps it on. Check
`/state` on the TV: with `"accessibility": true` under `permissions`, you usually need no automation.

Without it, the app survives only when it runs as a foreground service at `oom_score_adj 200`, and
that happens **only if it was started from a foreground context**. So the recovery command must start
the **activity**, not the service — `am start-foreground-service` lands on adj 500 and gets frozen
again within seconds.

This automation restarts PiPup whenever the integration reports the TV as unreachable while ADB is
still answering, but only while the home screen is in front. It needs the
[Android TV / ADB integration](https://www.home-assistant.io/integrations/androidtv/) for the same TV.

```yaml
alias: PiPup keep-alive (TCL)
description: >
  Restarts PiPup on a TCL Google TV after the vendor guard killed or froze it.
  Starts the activity (not the service): only a foreground start survives.
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.pipup_living_room_connectivity
    to: "off"
    for: "00:10:00"
  - trigger: time_pattern
    minutes: /15          # retry while PiPup stays down
  - trigger: time
    at: "05:00:00"        # daily check
conditions:
  # only on the home screen: the restart opens PiPup and then presses Home, which
  # would throw you out of any app you are watching. Not the player's state: not
  # every app is recognised as "playing" (PiPup #76).
  - condition: state
    entity_id: media_player.android_tv_living_room
    attribute: app_id
    state:
      - com.google.android.apps.tv.launcherx   # Google TV home screen
      - com.google.android.tvlauncher          # Android TV home screen
  - condition: or
    conditions:
      - condition: state
        entity_id: binary_sensor.pipup_living_room_connectivity
        state: "off"
      - condition: state
        entity_id: binary_sensor.pipup_living_room_connectivity
        state: "unavailable"
actions:
  - action: androidtv.adb_command
    continue_on_error: true
    target:
      entity_id: media_player.android_tv_living_room
    data:
      command: >-
        input keyevent KEYCODE_WAKEUP; sleep 2;
        am start -n nl.rogro82.pipup/.MainActivity; sleep 3;
        input keyevent KEYCODE_HOME
```

Notes from running this in practice:

- **Do not gate the command on `ps | grep pipup`.** A frozen process is still listed, so the guard
  short-circuits exactly when you need the restart. Starting unconditionally is safe.
- The `app_id` condition keeps the automation from interrupting viewing. Earlier versions of this
  example only skipped a TV that was `playing`, but the Android TV integration decides that per app,
  so a film in an app it does not recognise could be cut off (PiPup #76). Check `app_id` on your TV's
  home screen and adjust the list if your launcher differs. The integration reports no `app_id` while
  the TV is off, so the condition also keeps the automation from switching the screen on at night.
- `KEYCODE_WAKEUP` is needed because `am start` does not reach the foreground while the TV is
  dreaming (screensaver). Note this wakes the screen — that is the price of the recovery.
- After the app is reachable again, an integration entry that failed to set up earlier stays in
  `setup_retry`; reload it (Settings → Devices & Services → PiPup → ⋮ → Reload) or the entities
  remain unavailable. Enabling/disabling the entry does not help — it is already enabled.
- If you monitor port 7979 externally (e.g. Uptime Kuma), that sensor is a good extra trigger,
  because it detects a dead server slightly sooner than the coordinator does.

<a id="security"></a>

## 🔒 Security

PiPup runs an **unauthenticated** HTTP server on each TV, so any device on the network can show
popups (including arbitrary JavaScript via a `web` popup). Keep PiPup TVs on a **trusted network
segment**. See the [app's Security section](https://github.com/mhoogenbosch/PiPup#security).

Web pages are kept out (app ≥ 1.4.1): a request sent by a page in a browser, recognised by its `Origin`
header, gets a 403, so a site you happen to visit cannot drive your TVs. A device on the network still can.

The one path with a login is the picture of the screen (app ≥ 1.0.0): it is off until you switch it on
under *Advanced install*, and then takes a token that only ADB can set. See
[A picture of the screen](#a-picture-of-the-screen).

Button presses arrive over a local-only webhook. To stop a device on the LAN from forging a
`pipup_button` event (which could drive a security-sensitive automation such as a door lock), this
integration mints a **single-use token** for every button popup, passes it in the callback URL, and
rejects any callback whose token is missing, unknown or expired. The token is bound to the popup it
was issued for: the event's `popup_id`, `label`, `device_id` and `device_name` come from what HA
showed, and a `button` that was not on that popup is rejected. Traffic to the TV is plain HTTP, so
the token can still be sniffed within its short window on an untrusted network — another reason to
keep these devices on a segment you control.

<a id="upgrading"></a>

## ⬆️ Upgrading

### Upgrading to 2.2.0

> [!IMPORTANT]
> **Breaking: ADB always uses PiPup's own key.** Until 2.1.x the *Advanced install* options had an
> **ADB key** choice, and a TV could use the Android TV integration's key (`.storage/androidtv_adbkey`).
> That key belongs to the Android TV integration, and a custom integration should not read another
> integration's credentials, so the choice is gone: ha-pipup always signs with its own key
> (`.storage/pipup_adbkey`).

What happens when you update:

- Nothing changes for a TV that already used PiPup's own key (the default), or that does not use ADB.
- A TV that used the Android TV integration's key is switched to PiPup's own key automatically, and gets
  a **repair** under *Settings → System → Repairs*: *PiPup &lt;TV&gt;: allow PiPup's own ADB key once*.
- Go to that TV with its remote and press **Submit** in the repair. Within 30 seconds the TV asks
  *Allow USB debugging?*: tick **Always allow from this computer** and choose **OK**. The repair is then
  gone. It also disappears by itself as soon as any ADB action with the new key works.
- No prompt on the TV? An earlier *Allow USB debugging?* that nobody answered can still be pending
  (Android shows one at a time). Answer or cancel it, and if the TV then still asks nothing, restart the
  TV and press **Submit** again.
- Until a TV allows the new key, only the ADB features fail on it (installing app updates over ADB,
  automatic updates on Android &lt; 12, keys over ADB, the grants). **Popups keep working.**

### Upgrading from ha-pipup 1.21 or older

A `pipup.dismiss` *without* `popup_id` used to remove whatever was on screen. Since 1.22.0 (app 0.24.0) it only
removes a popup that was shown **without** an id. Pass the same `popup_id` as in `pipup.show`, or `all: true`.

<a id="removing-a-tv"></a>

## 🗑️ Removing a TV

Remove the entry under Settings → Devices & Services. Its options and overlays go with it. The app stays on the
TV; add the TV again and popups work at once, with default options.

<a id="built-on-ha-pipup"></a>

## 🏗️ Built on ha-pipup

Projects by others that use ha-pipup's public actions and events:

- [Easy Alerts TV](https://github.com/Ltek/easy-alerts-tv) by @Ltek: shows the alerts of his
  [Easy Alerts & Popups](https://github.com/Ltek/easy-alert-popups) as popups on your TVs, with
  **Acknowledge** and **Snooze** on the remote, and closes them when the alert clears anywhere.

Built something on ha-pipup? Open an issue and it can go on this list.

<a id="credits"></a>

## 🙏 Credits

[David Bebawy (davbebawy)](https://github.com/davbebawy) built push instead of poll, overlays, several popups at
once, see-through popups and the update source option (1.22.0); [andrewm1205](https://github.com/andrewm1205)
added the top and bottom center positions (1.19.0); [pelkiegr](https://github.com/pelkiegr) the camera popup look
and the button style.

<a id="running-the-tests"></a>

## 🧪 Running the tests

Python 3.14 (3.13 resolves to an old Home Assistant and about 100 tests fail), with the camera and stream extras.
`habluetooth` 10 breaks the test fixtures of pytest-homeassistant-custom-component 0.13.375, hence the pin:

```
uv run --no-project --python 3.14 --with pytest-homeassistant-custom-component --with 'habluetooth<10' --with 'adb-shell[async]' --with aiofiles --with PyTurboJPEG --with av --with numpy -- python -m pytest -q
```

<a id="license"></a>

## 📄 License

[MIT](LICENSE).

<a id="changelog"></a>

## 📜 Changelog

See [CHANGELOG.md](CHANGELOG.md) — every version also has a
[GitHub release](https://github.com/mhoogenbosch/ha-pipup/releases) with the full story in English and
Dutch. Features that need a matching app version are marked there.
