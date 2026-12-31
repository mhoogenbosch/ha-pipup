"""Option labels stay short enough for a phone; the explanation goes below the field."""

import json
from pathlib import Path

import pytest

PIPUP = Path(__file__).parent.parent / "custom_components" / "pipup"
MAX_LABEL = 40


@pytest.mark.parametrize("name", ["strings.json", "translations/en.json", "translations/nl.json"])
def test_option_labels_fit_a_phone(name: str) -> None:
    step = json.loads((PIPUP / name).read_text(encoding="utf-8"))["options"]["step"]["init"]
    labels = dict(step["data"])
    for section in step["sections"].values():
        labels.update(section["data"])
    too_long = {key: text for key, text in labels.items() if len(text) > MAX_LABEL}
    assert not too_long
