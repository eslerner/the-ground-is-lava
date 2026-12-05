"""Module to handle events in the game loop."""

import pygame

from data_structs import StateKeys
from device_utils import is_tap_event, is_touch_event


def handle_events(state, player, lavas):
    """Route Pygame events based on the current game phase."""
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            state[StateKeys.RUNNING] = False
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                state[StateKeys.RUNNING] = False
                return

            if event.key == pygame.K_SPACE:
                _handle_start_press(state, player, lavas)
                continue

        if state["phase"] == "PLAYING":
            player.handle_event(event)
            continue

        # Start / Game Over screens: a tap acts like pressing space on mobile.
        if is_touch_event(event):
            player.enable_mobile_mode()
        if is_tap_event(event, is_mobile=player.is_mobile):
            _handle_start_press(state, player, lavas)


def _handle_start_press(state, player, lavas):
    """Start the game from the title prompt or restart after Game Over."""
    if state["phase"] == "START":
        state["phase"] = "PLAYING"
    elif state["phase"] == "GAME_OVER" and player.hud.game_over_timer <= 0:
        player.reset()
        for lava in lavas:
            lava.reset()
        state["phase"] = "PLAYING"
