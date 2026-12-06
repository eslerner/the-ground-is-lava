"""Unit tests for Player jump mechanics and configuration loading."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame

from src.config.configs import load_game_config
from src.entities.player import Player


def test_config_loading():
    """Verify that the config.json file loads successfully with required keys."""
    config = load_game_config()
    assert isinstance(config, dict), "Config should load as a dictionary"
    assert "gravity" in config
    assert "jump_power" in config
    assert "player_speed" in config


def test_player_jump_cycle():
    """Verify that triggering a jump cycles correctly and returns to baseline Y."""
    pygame.init()
    pygame.display.set_mode((1, 1))  # Required for .convert_alpha() in HeadsUpDisplay
    config = load_game_config()

    # Initialize player at a known position
    start_x, start_y = 640.0, 500.0
    player = Player(start_x, start_y, config)

    # Initial state checks
    assert not player.jump_state.is_jumping
    assert player.jump_state.z == 0.0
    assert player.pos.y == start_y

    # Simulate pressing the 'W' key
    jump_event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w)
    player.handle_gameplay_input(jump_event)

    # Verify jump triggered
    assert player.jump_state.is_jumping
    assert player.jump_state.vel == config["jump_power"]

    # Simulate game frames (60 FPS) until the jump finishes
    dt = 1.0 / 60.0
    max_frames = 150  # Safety limit to prevent infinite loops if physics break
    frames_run = 0

    while player.jump_state.is_jumping and frames_run < max_frames:
        player.update(dt)
        frames_run += 1

    # Verify the jump concluded cleanly
    assert not player.jump_state.is_jumping, "Player should have landed by now"
    assert player.jump_state.z == 0.0, "Jump height Z should reset to 0"
    assert player.jump_state.vel == 0.0, "Jump velocity should reset to 0"
    assert (
        player.pos.y == player.config.spawn_pos.y
    ), "Player Y position must snap back to exact baseline"
