"""Shared pytest fixtures."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
import pytest

from config.configs import load_config


@pytest.fixture(name="config")
def fixture_config() -> dict:
    """Initialize headless Pygame at the game's resolution and load the config."""
    pygame.init()
    pygame.display.set_mode((1280, 720))  # also needed for .convert_alpha()
    pygame.event.clear()
    return load_config()
