# Tascam BD-MP4K for Home Assistant

[![Hassfest](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/hassfest.yml/badge.svg?branch=main)](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/hassfest.yml)
[![HACS validation](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/hacs.yml/badge.svg?branch=main)](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/hacs.yml)
[![CodeQL](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/codeql.yml)
[![Ruff](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/ruff.yml/badge.svg?branch=main)](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/ruff.yml)
[![Tests](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/tests.yml)
[![HACS custom](https://img.shields.io/badge/HACS-custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Quality scale: Gold (aligned)](https://img.shields.io/badge/quality%20scale-gold%20(aligned)-ffd700.svg)](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
[![Local only](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/local-only.yml/badge.svg?branch=main)](https://github.com/Videobarista/tascam_bdmp4k/actions/workflows/local-only.yml)
[![IoT class](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FVideobarista%2Ftascam_bdmp4k%2Fmain%2Fcustom_components%2Ftascam_bdmp4k%2Fmanifest.json&query=%24.iot_class&label=IoT%20class&color=41BDF5)](#local-only)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Code style: Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Release](https://img.shields.io/github/v/release/Videobarista/tascam_bdmp4k?display_name=tag)](https://github.com/Videobarista/tascam_bdmp4k/releases)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/Videobarista/tascam_bdmp4k/badge)](https://scorecard.dev/viewer/?uri=github.com/Videobarista/tascam_bdmp4k)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Videobarista&repository=tascam_bdmp4k&category=integration)

Control a **Tascam BD-MP4K** professional Blu-ray player from Home Assistant over its
Ethernet control protocol (TCP port 9030): transport control, disc and playback status,
elapsed and remaining time, menu navigation, and power on with Wake-on-LAN.

## What you can do with it

- **Set the scene.** Let the lights and the blinds follow the film: down when it plays, up
  when it is paused or finished.
- **Start from one button.** Switch the player on together with the projector and the sound,
  from a dashboard, a voice assistant or a wall button.
- **Lose the remote.** All menu buttons are available, so a film can be started from a phone
  or a touch panel.
- **Keep an eye on a screening.** See what is playing and how long it still takes, and get a
  message before the end.

There are ready-made automations under [Examples](#examples).

## Supported devices

- **Tascam BD-MP4K**, over its network connection (Ethernet).

Not supported:

- Other Tascam and TEAC players, such as the BD-MP1. Their protocol may look alike, but none
  of them has been tested.
- The RS-232C port of the BD-MP4K.

## Entities

All entities belong to one device, **Tascam BD-MP4K**.

| Entity | Type | Description |
|---|---|---|
| Tascam BD-MP4K | Media player | Play, pause, stop, next/previous chapter, standby, and power on via Wake-on-LAN when a MAC address is set. Shows the position and the duration (elapsed + remaining time). |
| Disc status | Sensor (enum) | No disc, disc present, loading disc, unknown disc, tray open, tray closed, tray error. |
| Playback status | Sensor (enum, diagnostic) | The player's exact mode: playing, paused, stopped, slow or search forward/reverse, and the menus. |
| Time remaining | Sensor (duration, s) | Numeric, so it works in templates and automations. Unknown when nothing plays. |
| Time elapsed | Sensor (duration, s) | The same position as the media player shows, as a separate sensor. |
| Current chapter | Sensor | Chapter (or file) number. |
| Current title | Sensor | Title (or CD track) number. |
| Tray open / Tray close | Button | Disc tray. |
| Arrow up / down / left / right | Button | Move the cursor in menus. |
| Menu home, enter, return, top (disc), popup | Button | Menu navigation. |
| Menu setup ¹ | Button (configuration) | Opens the player's setup menu. |
| Display info ¹ | Button | On-screen information. |
| Subtitle next | Button | Next subtitle language. |
| Mute on / Mute off ¹ | Button | Audio mute. |
| Power off (standby) | Button | Puts the player in standby, like the media player does. |

¹ Disabled by default, because few people need it.
Enable it on the device page: open the entity, then its settings. Entities you already had
stay as they are.

**When the player is in standby**, the media player shows **off** if a MAC address is set,
because Home Assistant can switch it on again. Without a MAC address it is *unavailable*. The
other entities are unavailable in both cases.

Names, states and messages are available in English and Dutch.

## Installation

### HACS (recommended)

Click the **Open in HACS** badge above, or
[this link](https://my.home-assistant.io/redirect/hacs_repository/?owner=Videobarista&repository=tascam_bdmp4k&category=integration),
to open this repository in HACS on your own Home Assistant instance. Download it and
restart Home Assistant.

Adding it by hand works too:

1. In HACS, open the menu (three dots) and choose **Custom repositories**.
2. Add `https://github.com/Videobarista/tascam_bdmp4k` with type **Integration**.
3. Download **Tascam BD-MP4K** and restart Home Assistant.

### Manual

1. Copy `custom_components/tascam_bdmp4k` into the `custom_components` folder of your
   Home Assistant configuration.
2. Restart Home Assistant.

## Configuration

### Adding the player

Go to **Settings → Devices & services → Add integration** and search for
**Tascam BD-MP4K**, or use
[this link](https://my.home-assistant.io/redirect/config_flow_start/?domain=tascam_bdmp4k).

| Field | Description |
|---|---|
| Host | IP address or host name of the player. |
| Port | TCP control port. The player always uses 9030. |
| MAC address | Optional. Needed to switch the player on with Wake-on-LAN; also shown on the device page. |

The connection is tested before the entry is created, so the player has to be switched on.
To switch it on from Home Assistant later, also enable network standby / Wake-on-LAN in the
player's own setup menu; without it the player ignores the magic packet.

### Changing the address or MAC address

Go to **Settings → Devices & services → Tascam BD-MP4K**, open the menu (three dots) next to
the entry and choose **Reconfigure**. Your entities, dashboards and automations stay as they
are. A new address is tested first, so switch the player on before you change it; the MAC
address can be changed at any time.

There are no other options.

## Data updates

The player pushes changes in playback, disc, chapter and title, including those made with its
own remote control. They show up in Home Assistant straight away. The remaining and elapsed
time are not pushed, so those are read every 10 seconds, together with everything else as a
fallback. A player in standby is contacted once per 10 seconds, without retries.

The BD-MP4K protocol requires that the TCP connection stays open and accepts **only one
client** at a time. The integration keeps a single shared connection for all entities and
keeps the 30 ms minimum interval between commands from the specification. The connection
is closed when the entry is unloaded and when Home Assistant stops, so the player's client
slot is freed straight away.

## Examples

Paste an example in a new automation with **Edit in YAML**, and replace the lights and the
phone with your own. Your entity IDs can be different, for example in another language.

### Lights follow the film

```yaml
alias: Lights follow the film
triggers:
  - trigger: state
    entity_id: media_player.tascam_bd_mp4k
    to: playing
    id: play
  - trigger: state
    entity_id: media_player.tascam_bd_mp4k
    from: playing
    to:
      - paused
      - idle
      - "off"
    id: break
actions:
  - if:
      - condition: trigger
        id: play
    then:
      - action: light.turn_off
        target:
          entity_id: light.living_room
        data:
          transition: 5
    else:
      - action: light.turn_on
        target:
          entity_id: light.living_room
        data:
          brightness_pct: 40
          transition: 2
```

### A message five minutes before the end

```yaml
alias: Film almost finished
triggers:
  - trigger: numeric_state
    entity_id: sensor.tascam_bd_mp4k_time_remaining
    below: 300
conditions:
  - condition: state
    entity_id: media_player.tascam_bd_mp4k
    state: playing
actions:
  - action: notify.mobile_app_my_phone
    data:
      message: The film ends in five minutes.
```

### Close a forgotten tray

```yaml
alias: Close a forgotten tray
triggers:
  - trigger: state
    entity_id: sensor.tascam_bd_mp4k_disc_status
    to: tray_open
    for:
      minutes: 10
actions:
  - action: button.press
    target:
      entity_id: button.tascam_bd_mp4k_tray_close
```

## Known limitations

- **Home Assistant does not find the player by itself.** The protocol has no discovery and
  the player did not show up in tests with Home Assistant's network discovery, so it is added
  by its address. Give it a fixed address (a reservation) in your router.
- **Power on over Ethernet is not part of the protocol.** The specification prescribes
  Wake-on-LAN, which this integration uses when a MAC address is set.
- **Only one controller can be connected at a time.** Disconnect other control systems
  (Bitfocus Companion, Crestron and the like) while using this integration.
- **Standby and a lost connection look the same.** The player leaves the network in standby,
  so Home Assistant cannot tell the difference.
- **No volume control.** The integration offers mute on and mute off only.
- The player refuses status requests that do not apply to its current mode, for example the
  remaining time while stopped. Those values show as *unknown*; that is normal.

## Troubleshooting

### "Failed to connect" when adding or reconfiguring the player

The player does not answer on the address you entered. Switch it on, check its address in its
own network menu, use port 9030, and disconnect other control systems: the player accepts one
client at a time.

### "The player refused this command"

The command does not work in the player's current mode, such as skipping a chapter while
nothing plays or using the arrows without a menu on screen. In an automation, a failed command
stops the rest of the actions. Add `continue_on_error: true` to the action if it should carry
on:

```yaml
- action: media_player.media_next_track
  target:
    entity_id: media_player.tascam_bd_mp4k
  continue_on_error: true
```

### The player does not switch on

Check that the MAC address is right and that network standby / Wake-on-LAN is enabled in the
player's setup menu. Wake-on-LAN is a broadcast, so Home Assistant and the player have to be in
the same network segment (VLAN).

### The entities go unavailable now and then

The player was in standby, or another control system claimed its single client slot. The log
says once when the player disappears and once when it is back.

### Still stuck?

Open the device page and choose **Download diagnostics**. The file shows what the player
reports, without your IP and MAC address, so it can be attached to an
[issue](https://github.com/Videobarista/tascam_bdmp4k/issues). To see every command, reply and
notification, enable debug logging:

```yaml
logger:
  default: info
  logs:
    custom_components.tascam_bdmp4k: debug
```

## Removal

1. Go to **Settings → Devices & services** and open **Tascam BD-MP4K**.
2. Open the menu (three dots) next to the entry and choose **Delete**.
3. To remove the files as well: in HACS, open **Tascam BD-MP4K** and choose **Remove**, or
   delete `custom_components/tascam_bdmp4k` for a manual installation. Restart Home
   Assistant afterwards.

Nothing is changed on the player itself.

## Quality scale

This integration is aligned with the **Gold** tier of the
[Home Assistant integration quality scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/),
which includes every Bronze and Silver rule. Home Assistant only grades integrations that ship
with Home Assistant itself, so this is a self-assessment, not an official rating.

Some rules do not apply to this player. The main one is discovery: it was built in version
2.7.0 and removed again, because Home Assistant did not find the player. The status and the
reason per rule are recorded in
[`quality_scale.yaml`](custom_components/tascam_bdmp4k/quality_scale.yaml).

## Development

The tests use Home Assistant's own test package, `pytest-homeassistant`, on the same
version as Home Assistant itself, and run on every push. To run them locally (Python 3.14):

```bash
pip install -r requirements_test.txt
pytest --cov --cov-report=term-missing
```

Code style is checked with [Ruff](https://docs.astral.sh/ruff/) (configuration in
`ruff.toml`); see [CONTRIBUTING.md](CONTRIBUTING.md).

## Local only

The integration only talks to your player, never to the internet or any other service:
one TCP connection to the configured address and port (9030 by default). The single
exception is Wake-on-LAN: with a MAC address set, power on sends one magic packet as a UDP
broadcast to port 9 on the local network. It holds only the player's MAC address and does
not leave your network segment.

Two automated checks back the **Local only** badge:

- `scripts/check_local_only.py` (the badge's workflow) reads the manifest and the code:
  local IoT class, no cloud, MQTT or webhook, no Python packages, no HTTP, no listeners,
  connections only from `protocol.py` and never to a fixed address, the broadcast only from
  `wol.py`, and no hard-coded internet addresses. Every address comes from your
  configuration.
- The tests run the real protocol client against a fake player and record every connection
  during the config flow, reconfiguration, setup, polling and commands, and check that all of them go to the
  configured address and port, and that Wake-on-LAN sends exactly one packet to the local
  broadcast address. The tests can only reach 127.0.0.1, so anything else would fail.

The **IoT class** badge shows the class declared in the manifest (`local_push`: the player
pushes changes over the local network).

This covers the integration itself; what Home Assistant does (for example its optional
analytics) is up to your Home Assistant settings.

## Security

The player's control protocol has no authentication or encryption, so anyone who can reach
port 9030 can control it. The integration only sends its own fixed commands and treats
everything the player sends as untrusted, but the real protection is the network: put the
player on an isolated VLAN and allow port 9030 only from Home Assistant. See
[SECURITY.md](SECURITY.md) for the safeguards and a recommended network setup.

## License

MIT — see [LICENSE](LICENSE).

## Disclaimer

This integration is not affiliated with or endorsed by TEAC Corporation. Tascam, TEAC and
BD-MP4K are trademarks of their respective owners. The icon and logo shown in Home
Assistant come from the [home-assistant/brands](https://github.com/home-assistant/brands)
repository; see [Brand/](Brand/README.md).
