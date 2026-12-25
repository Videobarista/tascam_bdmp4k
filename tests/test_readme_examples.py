"""The automations in the README are valid, and work with the entities a new user gets."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry, async_mock_service
import yaml

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import FakePlayer

README = Path(__file__).resolve().parents[1] / "README.md"


def _examples() -> dict[str, dict[str, Any]]:
    """Return the automations under "Examples" by their name."""
    section = README.read_text(encoding="utf-8").split("\n## Examples\n")[1].split("\n## ")[0]
    blocks = [yaml.safe_load(block) for block in re.findall(r"```yaml\n(.*?)```", section, re.S)]
    return {block["alias"]: block for block in blocks}


@pytest.fixture
async def examples(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry, tmp_path: Path
) -> dict[str, dict[str, Any]]:
    """Set up a player and all examples."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    # The automation integration writes its default blueprints to the configuration folder.
    hass.config.config_dir = str(tmp_path)
    automations = _examples()
    assert await async_setup_component(
        hass, "automation", {"automation": list(automations.values())}
    )
    await hass.async_block_till_done()
    return automations


async def test_examples_are_valid(hass: HomeAssistant, examples: dict[str, dict[str, Any]]) -> None:
    """Home Assistant accepts every example, and the player's entities in it exist."""
    assert len(examples) == 3
    states = hass.states.async_all("automation")
    assert {state.name for state in states} == set(examples)
    assert {state.state for state in states} == {"on"}

    used = set(re.findall(r"\w+\.tascam_bd_mp4k\w*", str(examples)))
    assert used
    assert {entity_id for entity_id in used if hass.states.get(entity_id) is None} == set()


@pytest.mark.usefixtures("examples")
async def test_lights_follow_the_film(hass: HomeAssistant, player: FakePlayer) -> None:
    """The lights come up on pause and go off when the film plays on."""
    turn_on = async_mock_service(hass, "light", "turn_on")
    turn_off = async_mock_service(hass, "light", "turn_off")
    assert player.notify is not None

    player.answers["!7?SST"] = "!7SSTPP"
    player.notify("!7SSTPP")
    await hass.async_block_till_done()
    assert [call.data[ATTR_ENTITY_ID] for call in turn_on] == [["light.living_room"]]
    assert not turn_off

    player.answers["!7?SST"] = "!7SSTPL"
    player.notify("!7SSTPL")
    await hass.async_block_till_done()
    assert len(turn_on) == 1
    assert len(turn_off) == 1


@pytest.mark.usefixtures("examples")
async def test_message_before_the_end(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """The message is sent once, when less than five minutes remain."""
    notify = async_mock_service(hass, "notify", "mobile_app_my_phone")
    for remaining in ("0000501", "0000459", "0000449"):
        player.answers["!7?SRT"] = f"!7SRT{remaining}"
        await mock_config_entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    assert len(notify) == 1
