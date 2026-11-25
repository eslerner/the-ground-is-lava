"""main.py to run main game loop"""

import pygame

from configs import load_config
from data_structs import Colors, StateKeys
from event_handler import handle_events
from lava import Lava
from player import Player


def init():
    """Initial setup of game vars."""
    pygame.init()

    config = load_config()

    screen = pygame.display.set_mode((config["screen_width"], config["screen_height"]))
    clock = pygame.time.Clock()

    center_width, center_height = screen.get_width() / 2, screen.get_height() / 2
    height_offset = center_height * 0.33

    player = Player(center_width, center_height + height_offset, config)
    lava = Lava(screen.get_width(), center_height + height_offset * 1.3, config)

    state = {
        StateKeys.RUNNING: True,
        StateKeys.DT: 0.0,
    }

    return screen, clock, state, player, lava, config


def update(state, player, lava):
    """Update thet game when events happen."""
    dt = state[StateKeys.DT]
    player.update(dt)
    lava.update(dt, player)

    # Check collision
    if lava.check_collision(player):
        player.take_hit()
        lava.reset()  # Send lava back so it waits for the reset animation
        if player.hud.lives <= 0:
            print("Game Over!")
            state[StateKeys.RUNNING] = False


def draw(screen, player, lava):
    """Draw the items on screen."""
    screen.fill(Colors.BLACK)
    center_height = screen.get_height() / 2

    pygame.draw.rect(
        screen,
        Colors.DARKGREY,
        pygame.Rect(0, center_height, screen.get_width(), center_height),
    )

    lava.draw(screen)
    player.draw(screen)
    player.draw_hud(screen)

    pygame.display.flip()


def main():
    """Main game loop."""
    screen, clock, state, player, lava, config = init()
    fps = config.get("fps", 60)

    while state[StateKeys.RUNNING]:
        handle_events(state, player)
        update(state, player, lava)
        draw(screen, player, lava)

        state[StateKeys.DT] = clock.tick(fps) / 1000

    pygame.quit()


if __name__ == "__main__":
    main()
