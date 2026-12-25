# Changelog

## 2.9.3

- Added: a fuzz test that feeds random and damaged messages to the protocol parser in every
  test run, and can be run by hand with Atheris
- CI: the HACS, hassfest and Ruff actions are pinned to an exact version
- No changes to the integration itself

## 2.9.2

- Fixed: Home Assistant logged a warning about outdated code when a MAC address was set. It
  did no harm, but would have stopped working in Home Assistant 2027.12
- Tests fail from now on when Home Assistant reports outdated code in the integration
- Added: the OpenSSF Scorecard check and badge

## 2.9.1

Aligned with the Gold tier of the Home Assistant quality scale.

- Added: **Reconfigure** changes the address, port or MAC address of a player without
  removing it
- Added: **Download diagnostics** on the device page, without the player's address and MAC
  address
- Added: icons that follow the disc and playback status
- Changed: a command that fails now shows a message (in English or Dutch) and stops the
  automation it is in; before, it only left a line in the log. Switching off a player that is
  already off is not an error
- Changed: a player in standby shows as unavailable when no MAC address is set, because Home
  Assistant cannot switch it on. With a MAC address it still shows as off
- Changed: the buttons Mute on, Mute off, Menu setup and Display info are disabled by default
  for new installations; existing entities stay as they are
- Changed: Playback status is a diagnostic entity and Menu setup a configuration entity
- The log says once when the player disappears and once when it is back
- Documentation: use cases, supported devices, automation examples and more troubleshooting
- Tests cover all code of the integration

## 2.8.0

- Added: the player's MAC address, when set for Wake-on-LAN, is shown on its device page
- Removed: network discovery from 2.7.0. Home Assistant only notices a device through a
  DHCP request it happens to catch, a name in the router's DNS or a router integration, and
  in practice it did not find the player. Adding the player by hand works as before
- Requires Home Assistant 2024.12 or newer again

## 2.7.0

- Added: Home Assistant finds the player on the network by itself. It shows up as
  discovered under Devices & services; confirm it and the player is added with its MAC
  address filled in, so Wake-on-LAN works straight away. The device is first asked for its
  BD-MP4K status, so other TEAC products are never offered
- Added: a player that is already set up follows a new IP address by itself, and gets its
  MAC address filled in if it had none, without being contacted
- Tests run on Home Assistant 2026.12 with Home Assistant's own test package
- Requires Home Assistant 2025.1 or newer

## 2.6.4

- The connection to the player is now closed cleanly when Home Assistant stops. Home
  Assistant does not unload integrations on shutdown, so until now the connection was left
  for the operating system to close when Home Assistant exited. It is now closed while
  Home Assistant shuts down, which frees the player's single client slot right away
- CI: CodeQL action updated to 4.39.5; Dependabot now bundles action updates into one
  pull request

## 2.6.3

- Added: a **Local only** check and badge. `scripts/check_local_only.py` verifies in CI that
  the integration can only reach the configured player (plus the local Wake-on-LAN
  broadcast), and a new test records every connection during the config flow, setup,
  polling and commands against a fake player
- Added: an **IoT class** badge, read from the manifest
- No functional changes

## 2.6.2

- Fixed: requests right after a status notification were still refused now and then. The
  player does not accept the controller's acknowledgement of a notification and repeats
  the notification anyway, and the reply could make it refuse the next request.
  Notifications are no longer acknowledged, as in other known BD-MP4K controllers; the
  repeat is harmless, because unchanged values are ignored
- Home Assistant no longer waits about 15 seconds at startup when the player is switched
  off: the first poll makes a single attempt, like later polls of a player in standby

## 2.6.1

- Fixed: status notifications were acknowledged too late for the player, which waits only
  30 ms, so it sent every notification twice and sometimes refused the next request;
  notifications are now acknowledged within about 10 ms and the ack keeps the 30 ms gap
- Fixed: right after a play or pause change the status could show unknown until the next
  poll; a status request the player does not answer now keeps the last known value
- Fixed: current chapter and title could stay unknown, because the player sends them as
  TNxxxx and GNMXxxxx instead of the documented TNMxxxx and GNMxxxx; both forms are read
  now, and chapter and title notifications update the sensors straight away
- Added: disc status "Loading disc", which the player reports while it loads a disc

## 2.6.0

- Added arrow buttons (up, down, left, right) to move the cursor in the player's menus

## 2.5.0

Security hardening, and a fresh start of the repository under Videobarista.

- Every command is checked before it is sent: only well-formed BD-MP4K commands from
  `const.py` can go out, so no carriage return or other value can reach the player
- Messages from the player longer than the protocol's 600-byte maximum are dropped; the
  receive buffer stays bounded whatever the device sends
- Fixed: a complete message longer than 16 characters that ended a network read was lost
- The player's busy reply (`@0BDERBUSY`) is recognised and the command is resent once,
  instead of being treated as a lost connection
- A player in standby is contacted once per poll without retries, instead of up to four
  connection attempts; it is still picked up at the next poll once it is switched on
- Status notifications that change nothing no longer cause state writes
- The config flow refuses a host with spaces or slashes (such as `http://`) and a port
  outside 1-65535 before connecting, instead of failing with an unexpected error
- `SECURITY.md` describes the safeguards and a recommended network setup
- Ruff now also runs the Bandit security rules; workflow actions are pinned to commit SHAs
  and checkout no longer keeps credentials
- Repository, links, code owner and copyright moved to Videobarista

## 2.4.0

- Aligned with the Bronze tier of the Home Assistant integration quality scale; the status
  per rule is recorded in `quality_scale.yaml`
- Added tests for the config flow, setup, polling, push notifications, the entities and the
  protocol client, plus a Tests workflow and badge
- The config flow explains each field, re-fills the form after an error, ignores an empty
  MAC address, and reports unexpected errors instead of failing silently
- The HACS brands check is enabled again: the icon and logo come from the
  home-assistant/brands repository
- Fixed: a message split across two network reads could be lost, which caused a missed reply
  and a retry; a status notification running straight into a reply is now told apart too
- The media position now carries the time it was read from the player
- Closing the connection now waits for the reader task to stop
- Moved the Ruff configuration to `ruff.toml` (line length 100) and reformatted the code
- README: entity table, configuration fields, removal instructions and a quality scale section

## 2.3.1

- Added the My Home Assistant "Open in HACS" badge, so the repository can
  be added to HACS with one click
- Added a My Home Assistant link for starting the config flow
- Pinned the workflow status badges to the main branch

## 2.3.0

- Renamed entities so that Home Assistant's alphabetical ordering groups
  them logically: tray controls, menu controls, mute and the time
  sensors now sit together
- Added manual trigger (workflow_dispatch) to the CodeQL workflow

## 2.2.1

- Reformatted the integration code so it passes `ruff format --check`
- Pinned the Ruff version in CI and `pyproject.toml` so a future Ruff
  release cannot break the check unexpectedly
- Updated `actions/checkout` to v5

## 2.2.0

- Added hassfest, HACS, CodeQL and Ruff validation workflows
- Added `SECURITY.md` with a security policy and threat model
- Added Dependabot for monthly GitHub Actions updates
- Added issue template and contributing guide
- Added `Brand/` folder describing how logos are handled
- Added entity icons (`icons.json`) and translated sensor states in
  English and Dutch
- Removed runtime assertions and silent exception handling from the
  protocol layer; all failure paths are now logged
- Corrected `iot_class` to `local_push`

## 2.1.2

- Commands that fail to connect are retried once after a short delay
- Commands sent while the player is off are logged at debug level

## 2.1.1

- Fixed a tokenizer issue where an `ack` arriving in the same TCP read
  as a status notification could be swallowed

## 2.1.0

- Added power on via Wake-on-LAN (optional MAC address)
- Switched to push-based updates with a persistent listener task

## 2.0.3

- Fixed a crash on unknown disc/playback status codes
- Media player reports "off" instead of "unavailable" when powered off

## 2.0.2

- Reconnect and retry once before marking the device unavailable
- Status notifications are acknowledged as the specification requires

## 2.0.1

- Switched license from GPL-3.0 to MIT

## 2.0.0

- Complete rewrite around a single persistent connection and a
  DataUpdateCoordinator
