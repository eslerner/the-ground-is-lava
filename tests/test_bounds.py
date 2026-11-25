"""Unit tests for arena boundary clamping mechanics."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame  # pylint: disable=wrong-import-position

from src.configs import load_config  # pylint: disable=wrong-import-position
from src.main import clamp_to_bounds  # pylint: disable=wrong-import-position
from src.player import Player  # pylint: disable=wrong-import-position


def _create_test_player() -> Player:
    """Initialize headless Pygame and return a Player instance."""
    pygame.init()
    pygame.display.set_mode((1, 1))
    config = load_config()
    return Player(640.0, 500.0, config)


def test_clamp_to_bounds_left_edge():
    """Verify player cannot move past the left edge (x < radius)."""
    player = _create_test_player()
    arena_width = 1280.0
    radius = player.config.radius

    # Move player far past the left edge
    player.pos.x = -50.0
    clamp_to_bounds(player, arena_width)

    assert player.pos.x == radius, "Player X should clamp to radius at the left edge"


def test_clamp_to_bounds_right_edge():
    """Verify player cannot move past the right edge (x > arena_width - radius)."""
    player = _create_test_player()
    arena_width = 1280.0
    radius = player.config.radius

    # Move player far past the right edge
    player.pos.x = arena_width + 100.0
    clamp_to_bounds(player, arena_width)

    assert (
        player.pos.x == arena_width - radius
    ), "Player X should clamp to arena_width - radius at the right edge"


def test_clamp_to_bounds_within_arena():
    """Verify player position is unchanged when already inside valid bounds."""
    player = _create_test_player()
    arena_width = 1280.0

    player.pos.x = 450.0
    clamp_to_bounds(player, arena_width)

    assert player.pos.x == 450.0, "Valid X coordinate should not be altered"
