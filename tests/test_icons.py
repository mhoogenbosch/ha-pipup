"""2.1.0b6: icons for every entity and action, in icons.json (translation keys)."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent / "custom_components" / "pipup"
# these keep the icon of their device class (connectivity, problem)
DEVICE_CLASS_ICON = {("binary_sensor", "connectivity"), ("binary_sensor", "permissions")}
MDI = re.compile(r"^mdi:[a-z0-9]+(-[a-z0-9]+)*$")


def _load(name: str) -> dict:
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def test_every_entity_has_an_icon() -> None:
    icons, strings = _load("icons.json"), _load("strings.json")
    for platform, keys in strings["entity"].items():
        for key in keys:
            if (platform, key) in DEVICE_CLASS_ICON:
                continue
            assert key in icons["entity"].get(platform, {}), (platform, key)


def test_no_icon_for_an_entity_that_does_not_exist() -> None:
    icons, strings = _load("icons.json"), _load("strings.json")
    for platform, keys in icons["entity"].items():
        for key in keys:
            assert key in strings["entity"][platform], (platform, key)


def test_every_action_has_an_icon() -> None:
    icons, strings = _load("icons.json"), _load("strings.json")
    assert set(icons["services"]) == set(strings["services"])


def test_icon_names_are_mdi_names() -> None:
    icons = _load("icons.json")
    names = [s["service"] for s in icons["services"].values()]
    for keys in icons["entity"].values():
        for entry in keys.values():
            names.append(entry["default"])
            names.extend(entry.get("state", {}).values())
    for name in names:
        assert MDI.match(name), name


def test_no_hard_coded_icons_override_icons_json() -> None:
    for path in ROOT.glob("*.py"):
        assert "_attr_icon" not in path.read_text(encoding="utf-8"), path.name
