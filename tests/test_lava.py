"""Unit tests for Lava hazard collision mechanics."""

import os

import pygame

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

from config_loader import load_config
from lava import Lava
from player import Player


def test_lava_collision_reduces_lives():
    """Verify that when active lava collides with a ground-level player, a life is lost."""
    pygame.init()
    config = load_config()

    screen_width = config.get("screen_width", 1280)
    ground_y = 360.0  # Center height of a 720p screen

    player = Player(640.0, ground_y, config)
    lava = Lava(screen_width, ground_y, config)

    # Force lava to be active and positioned directly on top of the player
    lava.active = True
    lava.x = player.pos.x - (lava.width / 2)  # Align X so they overlap
    lava.y = ground_y - lava.height  # Place on ground level

    # Initial lives check
    initial_lives = player.lives
    assert initial_lives > 0

    # Check collision and simulate life subtraction (matching main.py loop logic)
    if lava.check_collision(player):
        player.lives -= 1
        lava.reset()

    assert (

        player.lives == initial_lives - 1
    ), "Player should lose 1 life upon colliding with lava"
    assert not lava.active, "Lava should deactivate and reset after a collision"
