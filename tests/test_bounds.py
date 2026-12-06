"""Unit tests for arena boundary clamping mechanics."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame  # pylint: disable=wrong-import-position

from src.config.configs import load_game_config  # pylint: disable=wrong-import-position
from src.entities.player import Player  # pylint: disable=wrong-import-position
from src.main import keep_player_inside_arena  # pylint: disable=wrong-import-position


def _setup_test_env() -> tuple[Player, float, float]:
    """Initialize headless Pygame and return a Player with config screen dimensions."""
    pygame.init()
    pygame.display.set_mode((1, 1))

    config = load_game_config()
    arena_width = float(config["screen_width"])
    arena_height = float(config["screen_height"])

    player = Player(arena_width / 2, arena_height / 2, config)
    return player, arena_width, arena_height


def test_clamp_to_bounds_left_edge():
    """Verify player cannot move past the left edge (x < radius)."""
    player, arena_width, _ = _setup_test_env()
    radius = player.config.radius

    # Move player far past the left edge
    player.pos.x = -50.0
    keep_player_inside_arena(player, arena_width)

    assert player.pos.x == radius, "Player X should clamp to radius at the left edge"


def test_clamp_to_bounds_right_edge():
    """Verify player cannot move past the right edge (x > arena_width - radius)."""
    player, arena_width, _ = _setup_test_env()
    radius = player.config.radius

    # Move player far past the right edge
    player.pos.x = arena_width + 100.0
    keep_player_inside_arena(player, arena_width)

    assert (
        player.pos.x == arena_width - radius
    ), "Player X should clamp to arena_width - radius at the right edge"


def test_clamp_to_bounds_within_arena():
    """Verify player position is unchanged when already inside valid bounds."""
    player, arena_width, _ = _setup_test_env()
    valid_x = arena_width * 0.35

    player.pos.x = valid_x
    keep_player_inside_arena(player, arena_width)

    assert player.pos.x == valid_x, "Valid X coordinate should not be altered"
