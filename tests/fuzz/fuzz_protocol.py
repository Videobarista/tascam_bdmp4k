"""Fuzz target for the messages the player sends.

The control protocol has no login, so anything that answers on the player's address can
send whatever it likes. This target feeds arbitrary bytes to the message parser and to
the check on outgoing commands: nothing unexpected may be raised, nothing malformed may
come out, and the receive buffer has to stay small.

tests/test_fuzz.py runs this target on random input with every test run, which takes less
than a second. For a longer search, guided by code coverage, run it by hand with Atheris
(Python 3.11 to 3.13 at the time of writing; Home Assistant is not needed):

    pip install atheris
    python tests/fuzz/fuzz_protocol.py -max_total_time=60
"""

from __future__ import annotations

import asyncio
from functools import cache
import importlib
from pathlib import Path
import re
import sys
import types

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "custom_components.tascam_bdmp4k"
MESSAGE = re.compile(r"!7[A-Z0-9]{3}[A-Z0-9+\-]*")
COMMAND = re.compile(r"!7\??[A-Z0-9+\-]+")


@cache
def load_protocol() -> types.ModuleType:
    """Import protocol.py; without Home Assistant, skip the package __init__."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    try:
        return importlib.import_module(f"{PACKAGE}.protocol")
    except ImportError:
        # Standalone: protocol.py only needs the standard library.
        for name, path in (
            ("custom_components", ROOT / "custom_components"),
            (PACKAGE, ROOT / "custom_components" / "tascam_bdmp4k"),
        ):
            module = types.ModuleType(name)
            module.__path__ = [str(path)]
            sys.modules[name] = module
        return importlib.import_module(f"{PACKAGE}.protocol")


@cache
def _loop() -> asyncio.AbstractEventLoop:
    """Return a loop to create futures with; it never runs."""
    return asyncio.new_event_loop()


def _check_message(message: str, limit: int) -> None:
    assert MESSAGE.fullmatch(message), message
    assert len(message) <= limit


def fuzz_one(data: bytes) -> None:
    """Run one input through the parser, the way the listener does."""
    protocol = load_protocol()
    limit = protocol.MAX_MESSAGE_LENGTH
    client = protocol.TascamClient("192.0.2.20", 9030)
    notifications: list[str] = []
    client.set_notification_callback(notifications.append)

    # The first two bytes choose the size of the reads, and whether a command or a
    # status request is waiting for its reply.
    size = data[0] + 1 if data else 1
    waiting = data[1] % 3 if len(data) > 1 else 0
    pending = types.SimpleNamespace(
        is_request=waiting == 2, acked=False, future=_loop().create_future()
    )
    if waiting:
        client._pending = pending

    stream = data[2:]
    buffer = ""
    for start in range(0, len(stream), size):
        buffer += stream[start : start + size].decode("ascii", errors="replace")
        buffer = client._dispatch_buffer(buffer, final=False)
        assert len(buffer) <= limit
    assert client._dispatch_buffer(buffer, final=True) == ""

    for message in notifications:
        _check_message(message, limit)
    if pending.future.done():
        if (error := pending.future.exception()) is not None:
            assert isinstance(error, protocol.TascamNackError)
        elif (answer := pending.future.result()) is not None:
            assert pending.is_request
            _check_message(answer, limit)

    # Whatever is asked for, only a well-formed command may ever be sent.
    command = stream.decode("utf-8", errors="replace")
    try:
        protocol.validate_command(command)
    except ValueError:
        return
    assert COMMAND.fullmatch(command), command
    assert len(command) < limit


def main() -> None:
    """Run the target with Atheris, guided by code coverage."""
    import atheris

    with atheris.instrument_imports(include=[PACKAGE]):
        load_protocol()
    atheris.Setup(sys.argv, fuzz_one)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
