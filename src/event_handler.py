"""Module to handle events in the game loop."""

import pygame
from data_structs import StateKeys
from config import JUMP_POWER


def handle_events(state):
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            state[StateKeys.RUNNING] = False
            return
        if (
            event.type == pygame.KEYDOWN
            and event.key == pygame.K_w
            and not state[StateKeys.IS_JUMPING.value]
        ):
            state[StateKeys.IS_JUMPING] = True
            state[StateKeys.JUMP_VEL] = JUMP_POWER
