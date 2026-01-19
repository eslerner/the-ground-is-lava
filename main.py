"""main.py to run main game loop"""

import pygame
from enum import StrEnum


# tuning constants
JUMP_POWER = 520.0  # initial upward velocity (pixels/second)
GRAVITY = -1400.0   # gravity (pixels/second^2), negative pulls z back down


class Colors(StrEnum):
    BLACK = "black"
    RED = "red"
    DARKGREY = "darkgrey"


class StateKeys(StrEnum):
    RUNNING = "running"
    DT = "dt"
    PLAYER_POS = "player_pos"
    JUMP_Z = "jump_z"
    JUMP_VEL = "jump_vel"
    IS_JUMPING = "is_jumping"

def init():
    pygame.init()
    screen = pygame.display.set_mode((1280, 720))
    clock = pygame.time.Clock()

    center_width, center_height = screen.get_width() / 2, screen.get_height() / 2
    height_offset = center_height * 0.33

    state = {
        StateKeys.RUNNING: True,
        StateKeys.DT: 0.0,
        StateKeys.PLAYER_POS: pygame.Vector2(center_width, center_height + height_offset),
        StateKeys.JUMP_Z: 0.0,
        StateKeys.JUMP_VEL: 0.0,
        StateKeys.IS_JUMPING: False,
    }

    return screen, clock, state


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


def update(state):
    dt = state[StateKeys.DT]
    keys = pygame.key.get_pressed()
    if keys[pygame.K_w] and not state[StateKeys.IS_JUMPING]:  # up
        state[StateKeys.PLAYER_POS].y -= 300 * dt

    if keys[pygame.K_a]:  # left
        state[StateKeys.PLAYER_POS].x -= 300 * dt
    if keys[pygame.K_d]:  # right
        state[StateKeys.PLAYER_POS].x += 300 * dt

    if state[StateKeys.IS_JUMPING]:
        state[StateKeys.JUMP_VEL] += GRAVITY * dt
        state[StateKeys.JUMP_Z] += state[StateKeys.JUMP_VEL] * dt
        if state[StateKeys.JUMP_Z] <= 0:
            state[StateKeys.JUMP_Z] = 0.0
            state[StateKeys.JUMP_VEL] = 0.0
            state[StateKeys.IS_JUMPING] = False


def draw(screen, state):
    screen.fill(Colors.BLACK)
    center_height = screen.get_height() / 2
    pygame.draw.rect(
        screen,
        Colors.DARKGREY,
        pygame.Rect(0, center_height, screen.get_width(), center_height),
    )

    draw_pos = state[StateKeys.PLAYER_POS].copy()
    draw_pos.y -= state[StateKeys.JUMP_Z]
    pygame.draw.circle(screen, Colors.RED, draw_pos, 40)
    pygame.display.flip()


def main():
    screen, clock, state = init()

    while state[StateKeys.RUNNING]:
        handle_events(state)
        update(state)
        draw(screen, state)

        state[StateKeys.DT] = clock.tick(60) / 1000  # fps

    pygame.quit()


if __name__ == "__main__":
    main()
