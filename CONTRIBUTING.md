# Contributing

Issues and pull requests are welcome. This is a hobby project, so responses may take a while.

## Reporting problems

Include the integration version, your Home Assistant version, the diagnostics file and debug
logs. The diagnostics file is on the device page (**Download diagnostics**) and leaves out your
IP and MAC address. Enable debug logging by adding this to `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.tascam_bdmp4k: debug
```

The protocol layer logs every command, reply and pushed notification at debug level, which
is usually enough to diagnose an issue.

## Checks

Every push and pull request runs Ruff, the tests, the local-only check, hassfest, HACS
validation and CodeQL. To run them locally (Python 3.14):

```bash
pip install ruff==0.16.8 -r requirements_test.txt
ruff check .
ruff format --check .
python3 scripts/check_local_only.py
pytest --cov --cov-report=term-missing
```

Ruff is configured in `ruff.toml`, in line with Home Assistant core style, and includes the
Bandit security rules (`S`). The tests use Home Assistant's own test package,
`pytest-homeassistant`, pinned to the same version as `homeassistant` in
`requirements_test.txt`; update both together. The protocol tests talk to a fake player on
127.0.0.1, so no hardware is needed. The tests fail when they cover less than 96% of the code,
and when Home Assistant reports outdated code in the integration.

`tests/test_fuzz.py` feeds random and damaged messages to the protocol parser and takes less
than a second. After a change to the parser, a longer search with
[Atheris](https://github.com/google/atheris) is useful (Python 3.11 to 3.13):

```bash
pip install atheris
python tests/fuzz/fuzz_protocol.py -max_total_time=60
```

The local-only check (`scripts/check_local_only.py`, standard library only) fails if the
integration could reach anything other than the configured player. If a change really
needs a new exception, add it to the settings block at the top of the script with an
explanation; never loosen the rules in general.

The [OpenSSF Scorecard](https://scorecard.dev/) rates the security of the repository itself, such
as pinned actions and workflow permissions. It runs after every push to `main` and once a week.

## Protocol documentation

The TEAC "BD-MP4K RS-232C/ETHERNET Protocol Specification" v1.01 is the authoritative
source. It is copyrighted by TEAC Corporation and is therefore not included in this
repository; it is available from TEAC/Tascam support.

## Adding commands

Commands and status requests live in `const.py`, named as in the specification. Entity
behaviour lives in `media_player.py`, `sensor.py` and `button.py`. The connection itself is
handled entirely in `protocol.py` and should not be duplicated elsewhere: the player accepts
only one client at a time.

Entities send commands with `_async_send_command()` from `entity.py`, which turns a failure
into a translated error. Every name, state and message goes in `strings.json`,
`translations/en.json` (identical) and `translations/nl.json`.

## Quality scale

The integration is aligned with the Gold tier. A change that affects a rule also updates
`custom_components/tascam_bdmp4k/quality_scale.yaml` and the README.
