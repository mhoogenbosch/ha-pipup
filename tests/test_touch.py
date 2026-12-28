"""`touch` on pipup.show: whether a popup takes touches; unset = the app decides."""
from __future__ import annotations

import pytest

from custom_components.pipup.services import SHOW_SCHEMA, build_device_payload


@pytest.mark.parametrize("value", [True, False])
def test_touch_is_sent_as_given(value: bool) -> None:
    assert build_device_payload(SHOW_SCHEMA({"title": "A", "touch": value}), {}, None)["touch"] is value


def test_touch_is_left_out_when_unset() -> None:
    assert "touch" not in build_device_payload(SHOW_SCHEMA({"title": "A"}), {}, None)
