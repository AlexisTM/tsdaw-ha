# TECO TSDAW for Home Assistant

Local HTTP integration for the TECO TSDAW 2-channel wifi astro time switch.

## Install

**Step 1: get the files into `custom_components/`.** Either via HACS:

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=AlexisTM&repository=tsdaw-ha&category=integration)

(requires [HACS](https://hacs.xyz/docs/use/download/download/) already
installed on that HA instance — otherwise this badge just errors) — or copy
`custom_components/teco_tsdaw/` into `config/custom_components/` by hand and
restart HA.

**Step 2: add the integration.** No HACS needed for this part:

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=teco_tsdaw)

Then enter the device IP.

## Entities

* Relay 1 / Relay 2 switches
* Diagnostics: battery, active mode per relay

## Options

Override mode: `temporary` (default, astro program may switch again later)
or `permanent` (HA command sticks).

## Protocol

* `POST /get_params`, body `names=a;b;c;` -> json of strings. State in `state_R1`/`state_R2`. Full name list below.
* `GET /get_manual` -> `ON,1,0;OFF,0,0` (state,mode per channel).
* `POST /set_manual`, fields `ch`, `state`, `temp` -> same snapshot, post-command.
* `POST /set_params`, `mode_active_Rn=1|2` -> valueless override toggle (1=temp, 2=perm).

Trap: sending `/set_manual` with the state a channel is already in cancels the
override (back to astro). The driver reads first, sends only on mismatch.

`/get_params` returns `wifi_pwd` in plaintext. Scrub HAR captures before sharing.

## get_params names

All 86 params the web UI reads (fw 1.64). `R<n>` = relay 1/2, `day<d>` = day 1-7.
Values are strings; examples from a real capture.

Status:

| name | example | meaning |
|---|---|---|
| `landing` | `0` | |
| `battery` | `0` | backup battery status |
| `current_date` | `2026-08-31` | |
| `current_time` | `13:20` | |
| `current_day` | `1. Monday` | |
| `fw_version` | `1.64` | |
| `device_configured` | `true` | |

Relay state and mode (per relay):

| name | example | meaning |
|---|---|---|
| `state_R<n>` | `OFF` | relay output, `ON`/`OFF` |
| `relay_action_R<n>` | `0` | |
| `mode_active_R<n>` | `4` | currently active mode (1=temp manual, 2=perm manual, others=auto states) |
| `mode_R<n>` | `1` | configured mode |

Astro program (per relay):

| name | example | meaning |
|---|---|---|
| `astro_set_mode_R<n>` | `1` | sunset action mode |
| `astro_set_day<d>_R<n>` | `true` | sunset rule enabled per weekday |
| `astro_rise_mode_R<n>` | `2` | sunrise action mode |
| `astro_rise_day<d>_R<n>` | `true` | sunrise rule enabled per weekday |
| `astro_output_R<n>` | `1` | |
| `astro_pulse_R<n>` | `1` | |
| `astro_cycle_on_R<n>` | `1` | |
| `astro_cycle_off_R<n>` | `1` | |
| `astro_cycle_start_R<n>` | `1` | |
| `sunset_offset_R<n>` | `0` | minutes |
| `sunrise_offset_R<n>` | `0` | minutes |
| `astro_intr_R<n>` | `false` | night interruption enabled |
| `astro_intr_toff_R<n>` | `00:00` | interruption off time |
| `astro_intr_ton_R<n>` | `00:00` | interruption on time |
| `astro_intr_doff_R<n>` | `5` | |
| `astro_intr_don_R<n>` | `5` | |

Location and time:

| name | example | meaning |
|---|---|---|
| `location` | `1` | position source (city list vs coordinates) |
| `astro_country` | `6` | index into the UI's city list |
| `astro_province` | `1` | |
| `astro_city` | `3` | |
| `latitude` | `50.85` | |
| `longitude` | `4.35` | |
| `time_form` | `1` | 12/24h |
| `first_day_of_week` | `1` | |
| `summer_time` | `1` | DST handling |
| `timezone_region` | `8` | |
| `timezone_city` | `8` | |
| `ntp_server` | `` | empty = default |
| `ntp_time_update` | `1440` | minutes |

Network (values redacted):

| name | meaning |
|---|---|
| `wifi_name` | SSID |
| `wifi_pwd` | wifi password, plaintext! |

Blank meanings are unmapped; enum values (`mode_active`, `astro_*_mode`,
`location`, ...) are indexes into dropdowns in `TECO_TSDAW_ovr.html`.
