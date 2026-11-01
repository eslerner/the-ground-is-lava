"""main.py to run main game loop"""

import pygame
from data_structs import Colors, StateKeys
from event_handler import handle_events
from player import Player
from lava import Lava
from config_loader import load_config


def init():
    pygame.init()
    
    config = load_config()
    
    screen = pygame.display.set_mode((config["screen_width"], config["screen_height"]))
    clock = pygame.time.Clock()

    center_width, center_height = screen.get_width() / 2, screen.get_height() / 2
    height_offset = center_height * 0.33

    player = Player(center_width, center_height + height_offset, config)
    lava = Lava(screen.get_width(), center_height + height_offset*1.3, config)

    state = {
        StateKeys.RUNNING: True,
        StateKeys.DT: 0.0,
    }

    return screen, clock, state, player, lava, config


def update(state, player, lava):
    dt = state[StateKeys.DT]
    player.update(dt)
    lava.update(dt)

    # Check collision between player and lava
    if lava.check_collision(player):
        player.lives -= 1
        lava.reset()  # Reset lava position after a hit so it doesn't multi-hit instantly
        if player.lives <= 0:
            print("Game Over!")
            state[StateKeys.RUNNING] = False


def draw(screen, player, lava):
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
    screen, clock, state, player, lava, config = init()
    fps = config.get("fps", 60)

    while state[StateKeys.RUNNING]:
        handle_events(state, player)
        update(state, player, lava)
        draw(screen, player, lava)

        state[StateKeys.DT] = clock.tick(fps) / 1000  # fps

    pygame.quit()


if __name__ == "__main__":
    main()
