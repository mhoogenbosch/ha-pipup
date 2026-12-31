"""Constants for the PiPup integration."""
from datetime import timedelta
from typing import Final

DOMAIN: Final = "pipup"

DEFAULT_PORT: Final = 7979
DEFAULT_SCAN_INTERVAL: Final = timedelta(seconds=15)
# While an app self-update runs: poll fast enough that the download percentage moves
# (an 8 MB APK takes a few seconds to ~15 s on Wi-Fi), back to normal afterwards.
UPDATE_POLL_INTERVAL: Final = timedelta(seconds=2)
# with push active the poll is only a liveness heartbeat (app >= 0.24.0)
PUSH_HEARTBEAT_INTERVAL: Final = timedelta(seconds=60)

CONF_SCAN_INTERVAL: Final = "scan_interval"
# the TV device this PiPup device hangs under; empty = found automatically by IP
CONF_PARENT_DEVICE: Final = "parent_device"
# Where app releases come from: "github:<owner>/<repo>", an http(s)
# folder URL holding releases.json + the APKs (a LAN mirror), or "off". Sent to the
# app too (app >= 0.24.0), so the TV's own check and this entity agree.
CONF_UPDATE_SOURCE: Final = "update_source"
DEFAULT_UPDATE_SOURCE: Final = "github:mhoogenbosch/PiPup"
UPDATE_SOURCE_OFF: Final = "off"
# Advanced install (options section): how the app is updated. App (default) = the
# app's own self-update, as before 1.29. Auto = that where it is silent (Android 12+),
# a built-in ADB install below that. ADB = always ADB.
CONF_ADVANCED_INSTALL: Final = "advanced_install"
CONF_INSTALL_METHOD: Final = "install_method"
INSTALL_METHOD_AUTO: Final = "auto"
INSTALL_METHOD_APP: Final = "app"
INSTALL_METHOD_ADB: Final = "adb"
INSTALL_METHODS: Final = [INSTALL_METHOD_APP, INSTALL_METHOD_AUTO, INSTALL_METHOD_ADB]
DEFAULT_INSTALL_METHOD: Final = INSTALL_METHOD_APP
CONF_ADB_PORT: Final = "adb_port"
DEFAULT_ADB_PORT: Final = 5555
# Grant self-heal: re-apply the app-ops a reinstall resets (overlay, install, TCL auto-start,
# accessibility) over ADB as soon as the app reports one missing. Off by default.
CONF_ADB_REGRANT: Final = "adb_regrant"
# 2.2.0: ADB always signs with PiPup's own key (.storage/pipup_adbkey). Until 2.1.x an
# option could pick the Android TV integration's key instead; another integration's key
# is not ours to read (HACS review). The migration to config entry 1.2 drops the option
# and raises ISSUE_ADB_OWN_KEY for every TV that used it.
LEGACY_CONF_ADB_KEY: Final = "adb_key"
LEGACY_ADB_KEY_ANDROIDTV: Final = "androidtv"
# Automatic updates (1.30.0): a new release is installed by itself inside a quiet
# window, one TV at a time; a failure retries the next night.
CONF_AUTO_UPDATE: Final = "auto_update"
CONF_QUIET_START: Final = "quiet_start"
CONF_QUIET_END: Final = "quiet_end"
# What is playing / pressing a button in an app (app >= 0.32.0, PiPup #83). Both are
# grants only ADB can give, so they live in the Advanced install section and are
# applied over ADB when saved. click_packages = the apps PiPup may press buttons in
# (comma-separated; empty = the control service is switched off).
CONF_MEDIA_ACCESS: Final = "media_access"
CONF_CLICK_PACKAGES: Final = "click_packages"
# TV state push (PiPup #119): the system properties and settings keys the app follows, a
# comma list of prop:<property> and system:|secure:|global:<settings key>. Sent over ADB
# only, because the app shows the values without a login. One sensor per key.
CONF_WATCH_KEYS: Final = "watch_keys"
# ha-pipup 1.32.0b3 (PiPup #83): also offer and install the app's prereleases (beta.N);
# only with the ADB install, where Home Assistant downloads the APK itself
CONF_BETA_UPDATES: Final = "beta_updates"
# The app in front and a picture of the screen (app >= 0.33.0, PiPup #88 and #89). Like
# the two above, only ADB can switch them on. foreground_app = usage access (package
# names only). screenshot = GET /screen.jpg; switching it on makes a token, which is sent
# to the app over ADB and kept here, since the app answers only a request that carries it.
CONF_FOREGROUND_APP: Final = "foreground_app"
# 2.1.0b5 (PiPup #95): READ_TV_LISTINGS over ADB, for the Watch Next tile (app >= 1.1.0-beta.5)
CONF_WATCH_NEXT: Final = "watch_next"
CONF_SCREENSHOT: Final = "screenshot"
CONF_SCREEN_TOKEN: Final = "screen_token"
# 2.1.0b1 (PiPup #95): turn the TV off with KEYCODE_SLEEP over ADB, as the remote's power
# button does, instead of the app's /power off (device admin lockNow). On a TCL lockNow is
# a deep sleep that only the physical remote wakes from. Needs a tested ADB setup.
CONF_SLEEP_OVER_ADB: Final = "sleep_over_adb"
DEFAULT_QUIET_START: Final = "03:00:00"
DEFAULT_QUIET_END: Final = "05:00:00"
# a repair only after this many failed nights in a row (or at once when the user
# has to fix something on the TV)
AUTO_UPDATE_MAX_FAILURES: Final = 3
ISSUE_AUTO_UPDATE_FAILED: Final = "auto_update_failed"
CONF_DEFAULT_POSITION: Final = "default_position"
DEFAULT_POSITION: Final = "top_right"
CONF_DEFAULT_DURATION: Final = "default_duration"
CONF_DEFAULT_MUTED: Final = "default_muted"
CONF_DEFAULT_MEDIA_WIDTH: Final = "default_media_width"
CONF_DEFAULT_MEDIA_HEIGHT: Final = "default_media_height"
CONF_DEFAULT_TITLE_COLOR: Final = "default_title_color"
CONF_DEFAULT_TITLE_SIZE: Final = "default_title_size"
CONF_DEFAULT_MESSAGE_COLOR: Final = "default_message_color"
CONF_DEFAULT_MESSAGE_SIZE: Final = "default_message_size"
CONF_DEFAULT_BACKGROUND_COLOR: Final = "default_background_color"
CONF_DEFAULT_BORDER_COLOR: Final = "default_border_color"
CONF_DEFAULT_BORDER_WIDTH: Final = "default_border_width"
CONF_DEFAULT_CORNER_RADIUS: Final = "default_corner_radius"
CONF_DEFAULT_ICON_POSITION: Final = "default_icon_position"
CONF_DEFAULT_ICON_WIDTH: Final = "default_icon_width"
CONF_DEFAULT_SOUND: Final = "default_sound"
CONF_DEFAULT_DISMISS_SCREENSAVER: Final = "default_dismiss_screensaver"
CONF_DEFAULT_BUTTON_SIZE: Final = "default_button_size"
# 2.1.0b3 (PiPup #101): fixed popup width in px; 0 = the width follows the content
CONF_DEFAULT_POPUP_WIDTH: Final = "default_popup_width"
CONF_DEFAULT_ANIMATION: Final = "default_animation"
CONF_DEFAULT_STACK: Final = "default_stack"
# 1.32.0b4 (ha-pipup #60): the decoder for the video route (RTSP/HLS through the app's
# player) on this TV: auto = the app decides (hardware, software on Android < 8 and on
# Amlogic), hardware, or software. A MediaTek TV on Android 8 froze on stacked video
# popups while Live TV held the hardware decoder; software decoding did not.
CONF_DEFAULT_VIDEO_DECODER: Final = "default_video_decoder"
VIDEO_DECODERS: Final = ["auto", "hardware", "software"]
CONF_NAME_SUFFIX: Final = "name_suffix"
# internal marker: which suffix we last applied to the entity registry names
CONF_NAME_SUFFIX_APPLIED: Final = "name_suffix_applied"

SERVICE_SHOW: Final = "show"
SERVICE_FIX_PERMISSION: Final = "fix_permission"
SERVICE_DISMISS: Final = "dismiss"
SERVICE_SYNC: Final = "sync"
SERVICE_LAUNCH_APP: Final = "launch_app"
SERVICE_SEND_KEY: Final = "send_key"
SERVICE_CLICK: Final = "click"
SERVICE_SEEK: Final = "seek"

ATTR_TITLE: Final = "title"
ATTR_MESSAGE: Final = "message"
ATTR_DURATION: Final = "duration"
ATTR_POPUP_ID: Final = "popup_id"
ATTR_POSITION: Final = "position"
ATTR_TITLE_COLOR: Final = "title_color"
ATTR_TITLE_SIZE: Final = "title_size"
ATTR_MESSAGE_COLOR: Final = "message_color"
ATTR_MESSAGE_SIZE: Final = "message_size"
ATTR_BACKGROUND_COLOR: Final = "background_color"
ATTR_IMAGE_URL: Final = "image_url"
ATTR_VIDEO_URL: Final = "video_url"
ATTR_BUFFER_MS: Final = "buffer_ms"
# app >= 0.17.2 (1.32.0b4, ha-pipup #60): true = software decoder, false = hardware, for
# this popup only; absent = the TV's Video decoder option
ATTR_SOFTWARE_DECODER: Final = "software_decoder"
ATTR_WEB_URL: Final = "web_url"
# app >= 0.25.0: WebRTC straight from a WHEP endpoint (go2rtc: /api/webrtc?src=<name>)
ATTR_WHEP_URL: Final = "whep_url"
# grid (app >= 0.29.0): a camera wall of WHEP streams
ATTR_GRID: Final = "grid"
ATTR_GRID_COLUMNS: Final = "grid_columns"
ATTR_GRID_FULLSCREEN: Final = "grid_fullscreen"
ATTR_GRID_LABELS: Final = "grid_labels"
# app >= 0.29.1: the popup window covers the whole display, system bars included
ATTR_FULLSCREEN: Final = "fullscreen"
ATTR_TOUCH: Final = "touch"
GRID_MAX_TILES: Final = 9
# TV control (app >= 0.29.0)
ATTR_PACKAGE: Final = "package"
ATTR_URI: Final = "uri"
ATTR_WAKE: Final = "wake"
ATTR_KEY: Final = "key"
KEYS: Final = [
    "play_pause", "play", "pause", "stop", "next", "previous",
    "rewind", "fast_forward", "home", "back",
    # 2.1.0b1 (PiPup #95): the remote's other buttons. The app presses D-pad/OK itself on
    # Android 13+ and closes system dialogs up to Android 11; the rest goes over ADB
    # (a TV with a tested ADB setup). Volume goes through the app's /volume.
    "up", "down", "left", "right", "ok", "menu", "power", "sleep", "wakeup",
    "volume_up", "volume_down", "mute", "channel_up", "channel_down", "info", "guide",
    "settings", "close_dialogs",
    # 2.1.0b3 (PiPup #95): start the screensaver, over ADB
    "screensaver",
]
# other names for a key in KEYS (what people call OK)
KEY_ALIASES: Final = {"center": "ok", "select": "ok", "enter": "ok"}
CONTROL_MIN_APP_VERSION: Final = "0.29.0"
# app >= 0.32.0 (PiPup #83): read/seek the media session, press a view in an app
ATTR_CLICK: Final = "click"
ATTR_ID: Final = "id"
ATTR_WAIT: Final = "wait"
# how the app presses the view (app >= 0.32.0-beta.2): "click" = accessibility click (default),
# "tap" = a touch on its centre, for apps that ignore the click (Plex, React Native) - only on
# devices with touch input; "ok" (app >= 0.32.0-beta.3) = focus the view and press OK, which
# below Android 13 ha-pipup does over ADB (KEYCODE_DPAD_CENTER)
ATTR_METHOD: Final = "method"
CLICK_METHODS: Final = ("click", "tap", "ok")
CLICK_METHOD_OK: Final = "ok"
ATTR_SEEK_POSITION: Final = "position"
ATTR_SEEK_OFFSET: Final = "offset"
# the app waits at most this long for a view to appear (POST /click, /launch)
CLICK_MAX_WAIT: Final = 30  # 15 before app 0.32.0-beta.2
MEDIA_CLICK_MIN_APP_VERSION: Final = "0.32.0"
FOREGROUND_SCREEN_MIN_APP_VERSION: Final = "0.33.0"
WATCH_NEXT_MIN_APP_VERSION: Final = "1.1.0"
ATTR_MEDIA_WIDTH: Final = "media_width"
ATTR_MEDIA_HEIGHT: Final = "media_height"
ATTR_MUTED: Final = "muted"
ATTR_CAMERA_ENTITY: Final = "camera_entity"
ATTR_CAMERA_MODE: Final = "camera_mode"
ATTR_TTS: Final = "tts"
ATTR_TTS_LANGUAGE: Final = "tts_language"
ATTR_BUTTONS: Final = "buttons"
ATTR_SHOW_PROGRESS: Final = "show_progress"
# app >= 1.1.0: a running time for {clock} in title/message, advanced on the TV between updates
ATTR_CLOCK: Final = "clock"
ATTR_URGENCY: Final = "urgency"
# app >= 0.7.0: explicit border styling, each overriding its part of `urgency`
ATTR_BORDER_COLOR: Final = "border_color"
ATTR_BORDER_WIDTH: Final = "border_width"
ATTR_CORNER_RADIUS: Final = "corner_radius"
# app >= 0.17.0: still image shown over a video/web stream until its first frame renders
ATTR_POSTER_URL: Final = "poster_url"
# app >= 0.32.0-beta.4 (PiPup #87): how the poster fills the media area, without the poster
# resizing that area; absent = the poster gives the area its aspect (as before)
ATTR_POSTER_MODE: Final = "poster_mode"
POSTER_MODES: Final = ["fit", "fill", "stretch", "center"]
# app >= 0.13.0: an icon beside the title/message block
ATTR_ICON: Final = "icon"
ATTR_ICON_POSITION: Final = "icon_position"
ATTR_ICON_WIDTH: Final = "icon_width"
# app >= 0.18.0: notification sound ("default" = built-in chime, or a URL) and screensaver handling
ATTR_SOUND: Final = "sound"
ATTR_SOUND_VOLUME: Final = "sound_volume"
ATTR_DISMISS_SCREENSAVER: Final = "dismiss_screensaver"
# app >= 0.19.0: compact buttons and entrance/exit animations
# app >= 0.19.1: outer margin of the popup around its content
ATTR_PADDING: Final = "padding"
#, app >= 0.24.0: see-through popups
ATTR_OPACITY: Final = "opacity"
ATTR_TRANSPARENT: Final = "transparent"
#, app >= 0.24.0: several popups at once
ATTR_BRING_TO_FRONT: Final = "bring_to_front"
ATTR_ALL: Final = "all"
ATTR_BUTTON_SIZE: Final = "button_size"
ATTR_POPUP_WIDTH: Final = "popup_width"
ATTR_BUTTON_COLOR: Final = "button_color"
ATTR_BUTTON_FOCUS_COLOR: Final = "button_focus_color"
ATTR_BUTTON_TEXT_COLOR: Final = "button_text_color"
ATTR_BUTTON_BORDER_COLOR: Final = "button_border_color"
ATTR_BUTTON_CORNER_RADIUS: Final = "button_corner_radius"
ATTR_LIVE_BADGE: Final = "live_badge"
ATTR_LIVE_BADGE_COLOR: Final = "live_badge_color"
ATTR_LIVE_BADGE_POSITION: Final = "live_badge_position"
LIVE_BADGE_POSITIONS: Final = ["top_left", "top_right", "bottom_left", "bottom_right"]
ATTR_MEDIA_FULL_BLEED: Final = "media_full_bleed"
ATTR_BUTTONS_INLINE: Final = "buttons_inline"
# 2.2.0 (PiPup #106, app >= 1.2.0): a press leaves the popup open; a button's own keep_open wins
ATTR_BUTTONS_KEEP_OPEN: Final = "buttons_keep_open"
ATTR_BUTTON_KEEP_OPEN: Final = "keep_open"
# 2.2.0 (PiPup #106): up to six buttons; the app puts more than three on several rows
MAX_BUTTONS: Final = 6
ATTR_ANIMATION: Final = "animation"
# app >= 0.27.0: line up with other popups at the same position (#64)
ATTR_STACK: Final = "stack"

URGENCIES: Final = ["info", "warning", "critical"]
ICON_POSITIONS: Final = ["left", "right"]
ANIMATIONS: Final = ["none", "fade", "slide_left", "slide_right", "slide_top", "slide_bottom"]
STACKS: Final = ["none", "vertical", "horizontal"]
DEFAULT_ICON_POSITION: Final = "left"

# Push (app >= 0.24.0): per-entry webhook id, stored in entry data.
# The id is the secret: the TV POSTs its /state JSON there on every change.
CONF_PUSH_WEBHOOK_ID: Final = "push_webhook_id"
# fired for every pushed event: event, reason, popup_id, removed_id, replaced_id, device_id
EVENT_PUSH: Final = "pipup_event"

# webhook that receives popup-button presses from the app; fires EVENT_BUTTON
WEBHOOK_ID: Final = "pipup_buttons"
EVENT_BUTTON: Final = "pipup_button"
# hass.data key holding the button-callback tokens (single use, unless a button keeps the popup open)
DATA_BUTTON_TOKENS: Final = "button_tokens"
# how long a button-callback token stays valid after the popup is shown
BUTTON_TOKEN_TTL: Final = timedelta(minutes=15)
# 2.2.0 (#106): a keep-open popup takes several presses for as long as it is shown; its token lives
# for the popup's duration plus this margin (an indefinite one: KEEP_OPEN_TOKEN_MAX) and ends
# earlier when the app reports the popup gone or a new popup with the same id replaces it
KEEP_OPEN_TOKEN_MARGIN: Final = timedelta(minutes=1)
KEEP_OPEN_TOKEN_MAX: Final = timedelta(hours=24)

# screen on/off (app >= 0.7.0): /state publishes what the device can actually do
POWER_STATE_ON: Final = "on"
POWER_STATE_OFF: Final = "off"
# how long the screen switch trusts its own optimistic state: the app's screenOn
# comes from PowerManager.isInteractive and lags a poll behind a fresh wake
POWER_OPTIMISTIC_TTL: Final = timedelta(seconds=20)
# extra refresh after a power call, to pick up the real state once it settled
POWER_SETTLE_DELAY: Final = 5

# repair issue raised when the overlay app-op is missing (popups stay invisible)
ISSUE_NO_OVERLAY: Final = "no_overlay_permission"
# 2.2.0: a TV that trusted the Android TV integration's key has to allow PiPup's own once
ISSUE_ADB_OWN_KEY: Final = "adb_own_key"
# 2.3.0: the TV runs another PiPup app; one issue per TV, the text depends on which kind
ISSUE_OTHER_APP: Final = "other_app"
# the same answer this many times in a row before the repair shows
OTHER_APP_CONFIRMATIONS: Final = 2
# 2.3.0: the grants set back over ADB keep disappearing, so the integration stopped
ISSUE_REGRANT_STOPPED: Final = "regrant_stopped"
# Same problem, different text: an issue may carry either a description (nothing to
# press) or a fix flow, never both - and whether the TV can show the screen decides
# which of the two the user gets.
ISSUE_NO_OVERLAY_FIXABLE: Final = "no_overlay_permission_fixable"

ATTR_PERMISSION: Final = "permission"
# "app" opens PiPup's own permission screen, "next" the first missing permission
PERMISSIONS: Final = ["app", "next", "overlay", "install", "admin", "accessibility"]

CAMERA_MODE_STREAM: Final = "stream"
CAMERA_MODE_MJPEG: Final = "mjpeg"
CAMERA_MODE_SNAPSHOT: Final = "snapshot"

POSITIONS: Final = {
    "top_right": 0,
    "top_left": 1,
    "bottom_right": 2,
    "bottom_left": 3,
    "center": 4,
    "top_center": 5,
    "bottom_center": 6,
    "center_left": 7,
    "center_right": 8,
}

# Positions the app only understands from a given version on. Older apps reject an
# unknown ordinal (the JSON parser fails the whole /notify), so pipup.show refuses to
# send them there instead of failing silently on the TV.
POSITION_MIN_APP_VERSION: Final = {
    "top_center": "0.22.0",
    "bottom_center": "0.22.0",
    "center_left": "0.26.0",
    "center_right": "0.26.0",
}
# Media types the app only understands from a given version on; an older app rejects the
# whole /notify on an unknown media type.
MEDIA_MIN_APP_VERSION: Final = {"whep": "0.25.0", "grid": "0.29.0"}
# Overlays (1.20.0): named web popups pinned over the TV picture, one
# config subentry each, with their settings as entities. Pages are a per-TV list in
# the options, one "Name | URL" line each.
SUBENTRY_OVERLAY: Final = "overlay"
CONF_OVERLAY_POPUP_ID: Final = "popup_id"
CONF_OVERLAY_PAGES: Final = "overlay_pages"
OVERLAY_CUSTOM_PAGE: Final = "Custom URL"
OVERLAY_LAYOUT_CUSTOM: Final = "Custom"
# name: (width, height, position)
OVERLAY_LAYOUTS: Final = {
    "Column right": (420, 900, "top_right"),
    "Column left": (420, 900, "top_left"),
    "Corner small": (480, 300, "top_right"),
    "Corner large": (720, 480, "top_right"),
    "Strip bottom": (1880, 240, "bottom_left"),
}
OVERLAY_SOUNDS: Final = ["none", "chime"]
OVERLAY_DEFAULTS: Final = {
    "page": None,  # first page in the list
    "custom_url": "",
    "layout": "Column right",
    "position": "top_right",
    "width": 420,
    "height": 900,
    "duration": 0,
    "padding": 6,
    "corner_radius": 0,
    "border_width": 0,
    "page_opacity": 100,
    "background_opacity": 80,
    "background_color": "#000000",
    "border_color": "",
    "title": "",
    "animation": "none",
    "sound": "none",
    "muted": True,
    "transparent": False,
    "bring_to_front": False,
    "touch": True,
}
# a settings change while the overlay is up redraws it after this many seconds, so a
# dragged slider sends one popup, not one per step
OVERLAY_REDRAW_DELAY: Final = 1.0
# how long the Show switch trusts its own call before the TV's push confirms it
OVERLAY_OPTIMISTIC_SECONDS: Final = 6
SIGNAL_OVERLAY_UPDATED: Final = "pipup_overlay_updated_{}"
