"""Tell our PiPup app from another one that answers on the same port (2.3.0b1).

The original PiPup and almost every fork share the package name, the port and the first
endpoints. Most have no /state: `PiPupClient.state` raises PiPupUnsupportedError for
those. One fork answers /state in our format on purpose, so it needs a look at the answer.
"""
from __future__ import annotations

import re
from typing import Any

# /state.source of our app, since 1.5.1
APP_SOURCE = "mhoogenbosch/PiPup"
_SOURCE_SINCE = (1, 5, 1)
# our app sends `haPipup` since this version; with a lower version it is someone else's
_HA_PIPUP_SINCE = (0, 21, 0)

OTHER_APP = "other_app"
OTHER_APP_VARIANT = "other_app_variant"


def is_variant(data: dict[str, Any] | None) -> bool:
    """True when /state is certainly not from our app; any doubt means False."""
    if not data:
        return False
    source = data.get("source")
    if source is not None:
        return source != APP_SOURCE
    match = re.match(r"v?(\d+)\.(\d+)\.(\d+)", str(data.get("version") or ""))
    if match is None:
        return False
    version = tuple(int(part) for part in match.groups())
    if version >= _SOURCE_SINCE:
        return True
    return "haPipup" in data and version < _HA_PIPUP_SINCE
