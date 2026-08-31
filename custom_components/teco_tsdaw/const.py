"""Constants for the TECO TSDAW integration."""

from datetime import timedelta

DOMAIN = "teco_tsdaw"

MANUFACTURER = "TECO"
MODEL = "TSDAW"

SCAN_INTERVAL = timedelta(seconds=15)

RELAYS = (1, 2)

CONF_OVERRIDE_MODE = "override_mode"
OVERRIDE_TEMPORARY = "temporary"  # astro program may take the relay back
OVERRIDE_PERMANENT = "permanent"
DEFAULT_OVERRIDE_MODE = OVERRIDE_TEMPORARY

POLL_NAMES = [
    "state_R1",
    "state_R2",
    "mode_active_R1",
    "mode_active_R2",
    "battery",
    "fw_version",
]
