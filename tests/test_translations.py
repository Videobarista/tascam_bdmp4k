"""The translations are complete, and every error the integration raises has a text."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

import pytest

INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "tascam_bdmp4k"


def _load(name: str) -> dict[str, Any]:
    return json.loads((INTEGRATION / name).read_text(encoding="utf-8"))


def _texts(data: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """Return all texts by their full key."""
    texts: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            texts |= _texts(value, f"{prefix}{key}.")
        else:
            texts[f"{prefix}{key}"] = value
    return texts


def test_english_equals_strings() -> None:
    """Home Assistant reads translations/en.json; strings.json is its source."""
    assert _load("translations/en.json") == _load("strings.json")


@pytest.mark.parametrize("language", ["nl"])
def test_translation_is_complete(language: str) -> None:
    """A translation has the same keys and placeholders as the English texts."""
    english = _texts(_load("strings.json"))
    translated = _texts(_load(f"translations/{language}.json"))
    assert translated.keys() == english.keys()
    for key, text in english.items():
        assert re.findall(r"{\w+}", translated[key]) == re.findall(r"{\w+}", text), key


def test_every_exception_is_translated() -> None:
    """The translation keys in the code are exactly those in strings.json."""
    code = "".join(
        (INTEGRATION / name).read_text(encoding="utf-8")
        for name in ("entity.py", "media_player.py")
    )
    used = set(re.findall(r'(?:\bkey|translation_key)\s*=\s*"(\w+)"', code))
    assert used == set(_load("strings.json")["exceptions"])
