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

# the device hands these out in plaintext, never request them
SECRET_PARAMS = ("wifi_pwd", "ap_pwd", "pin", "cloud_key")

_DEVICE_PARAMS = [
    "battery",
    "current_date",
    "current_time",
    "fw_version",
    "device_configured",
    "ntp_synced",
    "time_set",
    "time_form",
    "date_form",
    "first_day_of_week",
    "summer_time",
    "timezone_region",
    "timezone_city",
    "ntp_server",
    "ntp_time_update",
    "time_correction",
    "language",
    "backlight",
    "location",
    "astro_country",
    "astro_province",
    "astro_city",
    "latitude",
    "longitude",
    "wifi_name",
    "wifi_client",
    "mode_wifi",
    "mode_pin",
    "mdns_hostname",
    "sht_hostname",
    "ip_addr",
    "mask",
    "gateway",
    "dns1",
    "dns2",
    "mac_addr",
    "cloud_enabled",
    "cloud_connected",
    "cloud_domain",
    "cloud_port",
]

_RELAY_PARAMS = [
    "label_R{r}",
    "state_R{r}",
    "relay_action_R{r}",
    "mode_active_R{r}",
    "mode_R{r}",
    "mode_manual_R{r}",
    "op_hours_R{r}",
    "astro_set_mode_R{r}",
    "astro_rise_mode_R{r}",
    *[f"astro_set_day{d}_R{{r}}" for d in range(1, 8)],
    *[f"astro_rise_day{d}_R{{r}}" for d in range(1, 8)],
    "astro_output_R{r}",
    "astro_pulse_R{r}",
    "astro_cycle_on_R{r}",
    "astro_cycle_off_R{r}",
    "astro_cycle_start_R{r}",
    "sunset_offset_R{r}",
    "sunrise_offset_R{r}",
    "astro_intr_R{r}",
    "astro_intr_toff_R{r}",
    "astro_intr_ton_R{r}",
    "astro_intr_doff_R{r}",
    "astro_intr_don_R{r}",
]

POLL_NAMES = _DEVICE_PARAMS + [p.format(r=r) for r in RELAYS for p in _RELAY_PARAMS]

WEEKDAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)

# Enum values are the <option value> indexes of the device web UI.

# mode_active_Rn / second field of /get_manual
ACTIVE_MODES = {
    "0": "idle",
    "1": "manual_temporary",
    "2": "manual_permanent",
    "3": "locked",
    "4": "time_program",
    "5": "astro_program",
    "6": "holiday",
    "7": "random_program",
    "8": "manual_temporary_delayed",
    "9": "manual_permanent_delayed",
}

# mode_Rn
RELAY_MODES = {
    "1": "time_program",
    "2": "holiday_time_program",
    "3": "astro_time_program",
    "4": "holiday_astro_time_program",
    "5": "random_program",
    "6": "locked",
}

# mode_manual_Rn: output while locked
LOCKED_STATES = {"1": "off", "2": "on"}

# astro_set_mode_Rn / astro_rise_mode_Rn
ASTRO_ACTIONS = {"1": "on", "2": "off", "3": "inactive"}

# astro_output_Rn
ASTRO_OUTPUTS = {"1": "on_off", "2": "pulse", "3": "cycle"}

# astro_cycle_start_Rn
CYCLE_STARTS = {"1": "start_on", "2": "start_off"}

# location
LOCATION_SOURCES = {"1": "city_list", "2": "coordinates"}

# time_form
TIME_FORMATS = {"1": "24h", "2": "12h"}

# first_day_of_week
FIRST_DAYS = {str(i + 1): day for i, day in enumerate(WEEKDAYS)}

# summer_time
SUMMER_TIME = {"1": "auto", "2": "off"}

# timezone_region
TIMEZONE_REGIONS = {
    "1": "africa",
    "2": "america",
    "3": "antarctica",
    "4": "arctic",
    "5": "asia",
    "6": "atlantic",
    "7": "australia",
    "8": "europe",
    "9": "indian",
    "10": "pacific",
    "11": "etc",
}

# language
LANGUAGES = {
    "1": "en",
    "2": "cs",
    "3": "ru",
    "4": "hu",
    "5": "es",
    "6": "pl",
    "7": "sk",
    "8": "de",
    "9": "bg",
    "10": "uk",
    "11": "hr",
    "12": "sl",
    "13": "sr",
    "14": "fr",
    "15": "nl",
}

# mode_wifi
WIFI_MODES = {"1": "on", "2": "off"}

# mode_pin
PIN_MODES = {
    "1": "inactive",
    "2": "device",
    "3": "device_and_web",
    "4": "web",
}

# time program "repeat" / "action" fields of the JSON endpoints
PROGRAM_REPEATS = {1: "daily", 2: "weekly", 3: "yearly"}
PROGRAM_ACTIONS = {1: "on", 2: "off", 3: "pulse", 4: "cycle"}
