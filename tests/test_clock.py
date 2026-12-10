"""{clock} (app >= 1.1.0): the clock field is passed through in the app's camelCase."""
from __future__ import annotations

import pytest
import voluptuous as vol

from custom_components.pipup.services import SHOW_SCHEMA, build_device_payload


def _payload(data: dict) -> dict:
    return build_device_payload({"title": "{clock}", **data}, {}, None)


def test_no_clock_by_default() -> None:
    assert "clock" not in _payload({})


def test_clock_is_sent() -> None:
    assert _payload({"clock": {"seconds": 3654, "running": True}})["clock"] == {
        "seconds": 3654,
        "running": True,
    }


def test_max_ahead_is_sent_as_camel_case() -> None:
    clock = _payload({"clock": {"seconds": 5, "running": False, "max_ahead": 10}})["clock"]
    assert clock == {"seconds": 5, "running": False, "maxAhead": 10}


def test_schema_coerces_template_strings() -> None:
    data = SHOW_SCHEMA({"title": "{clock}", "clock": {"seconds": "3654", "running": "true"}})
    assert data["clock"] == {"seconds": 3654, "running": True}


@pytest.mark.parametrize(
    "clock",
    [
        {"seconds": 10},                                   # running is required
        {"running": True},                                 # seconds is required
        {"seconds": -1, "running": True},
        {"seconds": 10, "running": True, "max_ahead": 61},
    ],
)
def test_schema_rejects_bad_clocks(clock: dict) -> None:
    with pytest.raises(vol.Invalid):
        SHOW_SCHEMA({"title": "{clock}", "clock": clock})
