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

## Devices and entities

One HA device for the TSDAW general infos, and one per relay. The default name
is `TECO TSDAW (<ip>) - Relay X` and can be changed in that unit.

Per relay (on the relay child device):

| entity                                                                                                        | source                                                                                       | writes        |
| ------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ------------- |
| switch (named after the relay)                                                                                | `/get_manual` state                                                                          | `/set_manual` |
| text `Name`                                                                                                   | `label_R<n>`                                                                                 | yes           |
| sensor `Active mode` (enum, see below)                                                                        | `/get_manual` mode, `mode_active_R<n>`                                                       |               |
| select `Mode`                                                                                                 | `mode_R<n>`                                                                                  | yes           |
| select `Locked output`                                                                                        | `mode_manual_R<n>`                                                                           | yes           |
| select `Sunset action` / `Sunrise action`                                                                     | `astro_set_mode_R<n>` / `astro_rise_mode_R<n>`                                               | yes           |
| switch `Sunset <weekday>` x7, `Sunrise <weekday>` x7                                                          | `astro_set_day<d>_R<n>` / `astro_rise_day<d>_R<n>`                                           | yes           |
| number `Sunset offset` / `Sunrise offset` (min)                                                               | `sunset_offset_R<n>` / `sunrise_offset_R<n>`                                                 | yes           |
| select `Astro output`, number `Astro pulse length` (s), `Astro cycle on/off time`, select `Astro cycle start` | `astro_output_R<n>`, `astro_pulse_R<n>`, `astro_cycle_on/off_R<n>`, `astro_cycle_start_R<n>` | yes           |
| switch `Night interruption`, time `... off time` / `... on time`, number `... off/on duration`                | `astro_intr_*_R<n>`                                                                          | yes           |
| sensor `Sunrise` / `Sunset` (timestamps, with the relay offsets)                                              | `/get_astro`                                                                                 |               |
| sensor `Next program` / `Last program` (timestamps, full list in attributes)                                  | `/get_program_schedule`, `/get_program_history`                                              |               |
| sensor `Time programs` (count, list in attributes)                                                            | `/get_time_programs`                                                                         |               |
| sensor `Operating hours`, `Relay action` (diagnostic)                                                         | `op_hours_R<n>`, `relay_action_R<n>`                                                         |               |

Device level:

| entity                                                                                                                                                                                                                      | source                                                                         | writes |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ | ------ |
| sensor `Sunrise (location)` / `Sunset (location)`                                                                                                                                                                           | `/get_astro`                                                                   |        |
| sensor `Holidays` (count, list in attributes)                                                                                                                                                                               | `/get_holidays`                                                                |        |
| select `Location source`, number `Latitude` / `Longitude`                                                                                                                                                                   | `location`, `latitude`, `longitude`                                            | yes    |
| select `Time format`, `First day of week`, `Daylight saving`, `Timezone region`, `Language`                                                                                                                                 | `time_form`, `first_day_of_week`, `summer_time`, `timezone_region`, `language` | yes    |
| text `NTP server`, number `NTP update interval` (min), `Time correction`                                                                                                                                                    | `ntp_server`, `ntp_time_update`, `time_correction`                             | yes    |
| diagnostics: `Device time`, `Time since NTP sync`, `Battery status`, `Wi-Fi SSID`, `Wi-Fi mode`, `PIN protection`, `IP address`, `mDNS hostname`, binary `Time set`, `Configured`, `Wi-Fi client`, `Cloud enabled`, `Cloud` | `/get_params`                                                                  |        |
| disabled by default: subnet mask, gateway, DNS, cloud domain/port, astro country/province/city index, timezone city index, date format index, backlight                                                                     | `/get_params`                                                                  |        |

Firmware version, serial (`sht_hostname`) and MAC land in the device info.
The HA diagnostics download contains every value of the last poll.

Only the essentials are enabled by default: the relay switch, `Name`,
`Active mode`, `Mode`, `Next program` and `Time programs`. Everything else is
created disabled; enable what you need from the device page.

## Time programs

The device runs a list of time programs (daily / weekly / yearly, action on /
off / pulse / cycle). They are read back into the `Time programs` sensor of
each relay (`programs` attribute, each entry carries its `program_id`) and
drive the `Next program` / `Last program` sensors. Three services edit them,
targeted at a relay device (or the TSDAW device plus `channel`):

- `teco_tsdaw.save_program`: `program_id` 0 adds, any other value replaces
  that program. `repeat` daily/weekly/yearly, `action` on/off/pulse/cycle,
  `time`, optional `date` + `every_year` (yearly), `weekdays` (weekly),
  `pulse` seconds, `cycle_on`/`cycle_off`/`cycle_start` (cycle).
- `teco_tsdaw.delete_program`: `program_id` from the sensor attributes.
- `teco_tsdaw.delete_all_programs`: wipes both relays' programs.

Example, switch relay 1 off every weekday at 22:00:

```yaml
action: teco_tsdaw.save_program
data:
  device_id: <relay device id>
  repeat: weekly
  action: "off"
  time: "22:00:00"
  weekdays: [monday, tuesday, wednesday, thursday, friday]
```

## Options

Override mode: `temporary` (default, astro program may switch again later)
or `permanent` (HA command sticks).

## Protocol

- `POST /get_params`, body `names=a;b;c;` -> json of strings. Full name list below.
- `POST /set_params`, form fields `name=value` -> empty. One or more params per
  call; this is how every writable entity above is set (e.g. `label_R1=Boiler`).
- `GET /get_manual` -> `ON,4,0;OFF,0,0`: per channel `state,mode,action[,elapsed,duration]`.
  `mode` is the active-mode enum below; the two extra fields appear while a
  timed manual override runs.
- `POST /set_manual`, fields `ch`, `state`, `temp` (`true`/`false`) -> same snapshot, post-command.
- `POST /set_params`, `mode_active_Rn=1|2` -> valueless override toggle (1=temp, 2=perm).
- `GET /get_astro?date=YYYY-MM-DD` -> `{"sunrise_r1":{"hours":7,"minutes":5}, "sunset_r1":..., "sunrise":..., "sunset":...}`
  (`_r<n>` include the relay offsets, bare ones are the raw location times).
- `GET /get_time_programs` -> `{"time_programs":[{"repeat":1,"action":2,"channel":1,"s_time":{"hours":16,"minutes":0}}]}`
- `GET /get_program_schedule`, `GET /get_program_history` -> same shape plus `id`
  and `year`/`month`/`day` in `s_time`: upcoming and past program runs.
- `GET /get_holidays` -> `{"holidays":[...]}`
- `POST /save_program`, form fields `program_id` (0 = add, else 1-based index in
  `get_time_programs`), `channel`, `repeat`, `output-action`, `pulse` (s), `on`,
  `off`, `s_with`, `s_date` (`YYYY-MM-DD`, `0` = every), `s_time` (`HH:MM`,
  `-1` = every), `day-1`..`day-7` = `on` for weekly programs. Weekly programs
  read back with a `days` array of 7 booleans.
- `POST /delete_program`, field `program_id`. `POST /delete_all_programs`, no fields.

Trap: sending `/set_manual` with the state a channel is already in cancels the
override (back to astro). The driver reads first, sends only on mismatch.

`/get_params` returns `wifi_pwd`, `ap_pwd`, `pin` and `cloud_key` in
plaintext. The integration never requests them. Scrub HAR captures and the
device backup json before sharing.

## Enums

Values are the `<option value>` indexes of the device web UI.

`mode_active_R<n>` / `/get_manual` mode (sensor `Active mode`):

| value | HA state                   | meaning                                       |
| ----- | -------------------------- | --------------------------------------------- |
| 0     | `idle`                     | no program active                             |
| 1     | `manual_temporary`         | manual override until the next program event  |
| 2     | `manual_permanent`         | manual override until cleared                 |
| 3     | `locked`                   | relay locked, manual control disabled         |
| 4     | `time_program`             | time program drives the relay                 |
| 5     | `astro_program`            | astro program drives the relay                |
| 6     | `holiday`                  | holiday program                               |
| 7     | `random_program`           | random program                                |
| 8     | `manual_temporary_delayed` | timed temporary override (`/get_manual` only) |
| 9     | `manual_permanent_delayed` | timed permanent override (`/get_manual` only) |

`mode_R<n>` (select `Mode`): 1 time program, 2 holiday + time program,
3 astro program, 4 holiday + astro program, 5 random program, 6 locked.

`mode_manual_R<n>` (output while locked): 1 off, 2 on.
`astro_set_mode_R<n>` / `astro_rise_mode_R<n>`: 1 switch on, 2 switch off, 3 inactive.
`astro_output_R<n>`: 1 on/off, 2 pulse, 3 cycle. `astro_cycle_start_R<n>`: 1 start on, 2 start off.
`location`: 1 city list, 2 coordinates. `time_form`: 1 24h, 2 12h.
`first_day_of_week`: 1 Monday .. 7 Sunday. `summer_time`: 1 auto, 2 off.
`timezone_region`: 1 Africa, 2 America, 3 Antarctica, 4 Arctic, 5 Asia,
6 Atlantic, 7 Australia, 8 Europe, 9 Indian, 10 Pacific, 11 Etc.
`language`: 1 en, 2 cs, 3 ru, 4 hu, 5 es, 6 pl, 7 sk, 8 de, 9 bg, 10 uk,
11 hr, 12 sl, 13 sr, 14 fr, 15 nl. `mode_wifi`: 1 on, 2 off.
`mode_pin`: 1 inactive, 2 device, 3 device + web, 4 web.
Program json `repeat`: 1 daily, 2 weekly, 3 yearly; `action`: 1 on, 2 off, 3 pulse, 4 cycle.

## get_params names

Everything the web UI reads (fw 1.64). `R<n>` = relay 1/2, `day<d>` = day 1-7.
Values are strings; examples from a real capture.

Status:

| name                | example      | meaning                                       |
| ------------------- | ------------ | --------------------------------------------- |
| `landing`           | `0`          | landing page of the web UI                    |
| `battery`           | `0`          | backup battery status                         |
| `current_date`      | `2026-08-31` |                                               |
| `current_time`      | `13:20`      |                                               |
| `current_day`       | `1. Monday`  |                                               |
| `fw_version`        | `1.64`       |                                               |
| `device_configured` | `true`       |                                               |
| `ntp_synced`        | `83802`      | seconds since last NTP sync, negative = never |
| `time_set`          | `1`          | clock is set                                  |

Relay (per relay):

| name                | example                 | meaning                                     |
| ------------------- | ----------------------- | ------------------------------------------- |
| `label_R<n>`        | `Chauffe eau principal` | relay name, writable                        |
| `state_R<n>`        | `OFF`                   | relay output, `ON`/`OFF`                    |
| `relay_action_R<n>` | `0`                     | running output action (icon only in the UI) |
| `mode_active_R<n>`  | `4`                     | active mode enum                            |
| `mode_R<n>`         | `1`                     | configured mode enum                        |
| `mode_manual_R<n>`  | `1`                     | output while locked                         |
| `op_hours_R<n>`     | `852`                   | operating hours counter                     |

Astro program (per relay):

| name                     | example | meaning                          |
| ------------------------ | ------- | -------------------------------- |
| `astro_set_mode_R<n>`    | `1`     | sunset action                    |
| `astro_set_day<d>_R<n>`  | `true`  | sunset rule enabled per weekday  |
| `astro_rise_mode_R<n>`   | `2`     | sunrise action                   |
| `astro_rise_day<d>_R<n>` | `true`  | sunrise rule enabled per weekday |
| `astro_output_R<n>`      | `1`     | output type                      |
| `astro_pulse_R<n>`       | `1`     | pulse length, seconds            |
| `astro_cycle_on_R<n>`    | `1`     | cycle on time, 1-120             |
| `astro_cycle_off_R<n>`   | `1`     | cycle off time, 1-120            |
| `astro_cycle_start_R<n>` | `1`     | cycle starts with on/off         |
| `sunset_offset_R<n>`     | `0`     | minutes, -359..359               |
| `sunrise_offset_R<n>`    | `0`     | minutes, -359..359               |
| `astro_intr_R<n>`        | `false` | night interruption enabled       |
| `astro_intr_toff_R<n>`   | `00:00` | interruption off time            |
| `astro_intr_ton_R<n>`    | `00:00` | interruption on time             |
| `astro_intr_doff_R<n>`   | `5`     | off duration, 5-60               |
| `astro_intr_don_R<n>`    | `5`     | on duration, 5-60                |

Location and time:

| name                | example | meaning                           |
| ------------------- | ------- | --------------------------------- |
| `location`          | `1`     | position source                   |
| `astro_country`     | `6`     | index into the UI's city list     |
| `astro_province`    | `1`     |                                   |
| `astro_city`        | `3`     |                                   |
| `latitude`          | `50.85` |                                   |
| `longitude`         | `4.35`  |                                   |
| `astro_sim`         | `1`     | astro simulation toggle of the UI |
| `time_form`         | `1`     | 12/24h                            |
| `date_form`         | `3`     | date format index 1-9             |
| `first_day_of_week` | `1`     |                                   |
| `summer_time`       | `1`     | DST handling                      |
| `timezone_region`   | `8`     |                                   |
| `timezone_city`     | `8`     | index within the region           |
| `ntp_server`        | ``      | empty = default                   |
| `ntp_time_update`   | `1440`  | minutes, 2-2880                   |
| `time_correction`   | `0`     | -20..20                           |
| `language`          | `14`    | device UI language                |
| `backlight`         | `1`     |                                   |

Network and service (values redacted where sensitive):

| name                                                                          | meaning                                 |
| ----------------------------------------------------------------------------- | --------------------------------------- |
| `wifi_client`                                                                 | `true` when joined to a wifi network    |
| `wifi_name`                                                                   | SSID                                    |
| `wifi_pwd`                                                                    | wifi password, plaintext!               |
| `ap_pwd`                                                                      | access point password, plaintext!       |
| `mode_wifi`                                                                   | wifi on/off                             |
| `mdns_hostname`, `sht_hostname`                                               | hostnames                               |
| `ip_mode`, `ip_addr`, `mask`, `gateway`, `dns1`, `dns2`, `mac_addr`           | IP config                               |
| `mode_pin`, `pin`                                                             | PIN protection mode and PIN, plaintext! |
| `cloud_enabled`, `cloud_connected`, `cloud_domain`, `cloud_port`, `cloud_key` | TECO cloud                              |
