"""Run the fuzz target on random and damaged messages with every test run.

The input is random but the same every time, so a failure can be repeated. See
tests/fuzz/fuzz_protocol.py for a longer search with Atheris.
"""

from __future__ import annotations

import random

from .fuzz.fuzz_protocol import fuzz_one

# What a real player sends, plus the edges of the protocol.
SEEDS = (
    b"ack",
    b"nack",
    b"@0BDERBUSY",
    b"ack+!7SET0011230",
    b"!7MSTTCack+!7SSTPL",
    b"!7TN0003!7GNMX0001!7TT0012",
    b"!7PLY",
    b"!7?SST",
    b"!7PLY\r!7PWR00",
    b"!7XYZ" + b"A" * 700,
)


def _damage(rng: random.Random, message: bytes) -> bytes:
    """Change, remove, repeat or insert a few bytes."""
    data = bytearray(message)
    for _ in range(rng.randint(1, 4)):
        position = rng.randint(0, len(data))
        match rng.randint(0, 3):
            case 0:
                data[position : position + 1] = rng.randbytes(1)
            case 1:
                del data[position : position + rng.randint(1, 8)]
            case 2:
                data[position:position] = data[:position]
            case _:
                data[position:position] = rng.choice(SEEDS)
    return bytes(data[:4096])


def test_seeds_and_damaged_messages() -> None:
    """Real messages, whole and damaged, in every read size and state."""
    rng = random.Random(9030)  # noqa: S311
    for seed in SEEDS:
        for waiting in range(3):
            fuzz_one(bytes((255, waiting)) + seed)
            fuzz_one(bytes((0, waiting)) + seed)
    for _ in range(3000):
        fuzz_one(rng.randbytes(2) + _damage(rng, rng.choice(SEEDS)))


def test_random_bytes() -> None:
    """Complete nonsense does no harm either."""
    rng = random.Random(7)  # noqa: S311
    for _ in range(2000):
        fuzz_one(rng.randbytes(rng.randint(0, 512)))
