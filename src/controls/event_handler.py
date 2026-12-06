"""Module to handle events in the game loop."""

import pygame

from config.data_structs import Difficulty, StateKeys
from controls.device_utils import is_touch_event


def is_menu_open(state, player) -> bool:
    """The difficulty menu shows at the start and once Game Over has faded."""
    return state["phase"] == "START" or (
        state["phase"] == "GAME_OVER" and player.hud.game_over_timer <= 0
    )


def handle_events(state, player, lanes, menu):
    """Route Pygame events based on the current game phase."""
    for event in pygame.event.get():
        if event.type == pygame.QUIT or (
            event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
        ):
            state[StateKeys.RUNNING] = False
            return

        if state["phase"] == "PLAYING":
            player.handle_event(event)
            continue

        if is_touch_event(event):
            player.enable_mobile_mode()
        if not is_menu_open(state, player):
            continue

        difficulty = menu.handle_event(event)
        if difficulty is not None:
            start_game(state, player, lanes, difficulty)


def start_game(state, player, lanes, difficulty: Difficulty):
    """Begin a fresh game at the chosen difficulty."""
    state[StateKeys.DIFFICULTY] = difficulty
    player.reset()
    for lane in lanes:
        lane.set_difficulty(difficulty)
    state["phase"] = "PLAYING"
