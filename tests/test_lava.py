"""Unit tests for Lava hazard collision mechanics."""

import os

import pygame

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

from configs import load_config
from lava import Lava
from player import Player


def test_lava_collision_reduces_lives():
    """Verify that when active lava collides with a ground-level player, a life is lost."""
    pygame.init()
    pygame.display.set_mode((1, 1))  # Required for .convert_alpha() in HeadsUpDisplay
    config = load_config()

    screen_width = config.get("screen_width", 1280)
    ground_y = 360.0  # Center height of a 720p screen

    player = Player(640.0, ground_y, config)
    lava = Lava(screen_width, ground_y, config)

    # Force lava to be active and positioned directly on top of the player
    lava.active = True
    lava.x = player.pos.x - (lava.config.width / 2)
    lava.rect.topleft = (int(lava.x), int(ground_y - lava.config.height))

    # Initial lives check
    initial_lives = player.hud.lives
    assert initial_lives > 0

    # Check collision and trigger player hit logic
    if lava.check_collision(player):
        player.take_hit()
        lava.reset()

    assert (
        player.hud.lives == initial_lives - 1
    ), "Player should lose 1 life upon colliding with lava"
    assert not lava.active, "Lava should deactivate and reset after a collision"
