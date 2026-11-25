"""Module to handle events in the game loop."""

import pygame

from data_structs import StateKeys


def handle_events(state, player):
    """Event handler."""
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            state[StateKeys.RUNNING] = False
            return

        player.handle_event(event)
