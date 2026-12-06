"""Shared pytest fixtures."""

import json
import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
import pytest

from config.configs import load_game_config
from config.data_structs import WebPageStorageKey


class FakePage:
    """Stands in for the web page: records posted messages, serves a lobby."""

    def __init__(self) -> None:
        self.posted: list[dict] = []
        self.storage: dict[str, str] = {}

    def post_json_message(self, payload: str) -> None:
        """Keep each message the game posts, decoded."""
        self.posted.append(json.loads(payload))

    def read_session_storage(self, key: str) -> str | None:
        """Serve what the page stored under key."""
        return self.storage.get(key)

    def set_lobby(self, **snapshot) -> None:
        """Store a lobby snapshot, as the page's session would."""
        self.storage[WebPageStorageKey.LOBBY] = json.dumps(snapshot)


@pytest.fixture(name="page")
def fixture_page() -> FakePage:
    """A fake web page for the game to talk to."""
    return FakePage()


@pytest.fixture(name="config")
def fixture_config() -> dict:
    """Initialize headless Pygame at the game's resolution and load the config."""
    pygame.init()
    pygame.display.set_mode((1280, 720))  # also needed for .convert_alpha()
    pygame.event.clear()
    return load_game_config()
