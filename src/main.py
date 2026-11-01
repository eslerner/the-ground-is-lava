"""main.py to run main game loop"""

import pygame
from data_structs import Colors, StateKeys
from event_handler import handle_events
from player import Player
from config_loader import load_config


def init():
    pygame.init()
    
    config = load_config()
    
    screen = pygame.display.set_mode((config["screen_width"], config["screen_height"]))
    clock = pygame.time.Clock()

    center_width, center_height = screen.get_width() / 2, screen.get_height() / 2
    height_offset = center_height * 0.33

    player = Player(center_width, center_height + height_offset, config)

    state = {
        StateKeys.RUNNING: True,
        StateKeys.DT: 0.0,
    }

    return screen, clock, state, player, config


def update(state, player):
    dt = state[StateKeys.DT]
    player.update(dt)


def draw(screen, player):
    screen.fill(Colors.BLACK)
    center_height = screen.get_height() / 2
    pygame.draw.rect(
        screen,
        Colors.DARKGREY,
        pygame.Rect(0, center_height, screen.get_width(), center_height),
    )

    player.draw(screen)
    player.draw_hud(screen)
    
    pygame.display.flip()


def main():
    screen, clock, state, player, config = init()
    fps = config.get("fps", 60)

    while state[StateKeys.RUNNING]:
        handle_events(state, player)
        update(state, player)
        draw(screen, player)

        state[StateKeys.DT] = clock.tick(fps) / 1000  # fps

    pygame.quit()


if __name__ == "__main__":
    main()
