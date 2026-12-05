"""main.py to run main game loop"""

import asyncio
import json
import sys

import pygame

from configs import load_config
from data_structs import Colors, StateKeys
from device_utils import is_phone_device
from event_handler import handle_events
from lava import Lava
from player import Player


def clamp_to_bounds(player: Player, arena_width: float):
    """Keep the player's horizontal position within the playable arena width."""
    min_x = player.config.radius
    max_x = arena_width - player.config.radius
    player.pos.x = max(min_x, min(player.pos.x, max_x))


def create_lavas(screen_width: int, ground_y: float, config: dict) -> list[Lava]:
    """Create one lava lane per direction, stacked so their y-ranges never overlap.

    The left-to-right lava sits with its bottom on ground_y. The right-to-left
    lava's top starts exactly where the first lava's bottom ends, putting it in
    the lane just in front of the first while still reaching the player's feet.
    """
    left_lava = Lava(screen_width, ground_y, config, Lava.LEFT_TO_RIGHT)
    right_lava = Lava(
        screen_width,
        left_lava.rect.bottom + left_lava.config.height,
        config,
        Lava.RIGHT_TO_LEFT,
    )
    return [left_lava, right_lava]


def init():
    """Initial setup of game vars."""
    pygame.init()

    config = load_config()
    screen_width = config["screen_width"]
    screen_height = config["screen_height"]

    screen = pygame.display.set_mode((screen_width, screen_height))
    clock = pygame.time.Clock()

    center_width, center_height = screen_width / 2, screen_height / 2
    height_offset = center_height * 0.33

    player = Player(
        center_width,
        center_height + height_offset,
        config,
        is_mobile=is_phone_device(),
    )
    lavas = create_lavas(screen_width, center_height + height_offset * 1.3, config)

    state = {
        StateKeys.RUNNING: True,
        StateKeys.DT: 0.0,
        "phase": "START",
    }

    return screen, clock, state, player, lavas, config


def update(state, player, lavas, arena_width: float):
    """Update the game based on current phase."""
    dt = state[StateKeys.DT]

    if state["phase"] == "GAME_OVER":
        player.hud.update(dt, active_gameplay=False)
        return

    if state["phase"] != "PLAYING":
        player.hud.update(dt, active_gameplay=False)
        return

    player.update(dt)
    clamp_to_bounds(player, arena_width)
    for lava in lavas:
        lava.update(dt, player)
    player.hud.update(dt, active_gameplay=True)

    for lava in lavas:
        if lava.check_collision(player):
            player.take_hit()
            lava.reset()
            if player.lives <= 0:
                state["phase"] = "GAME_OVER"
                player.hud.trigger_game_over()
                send_score_to_react(player.hud.score)
            break


def draw(screen, state, player, lavas):
    """Draw the items and UI overlays on screen."""
    screen.fill(Colors.BLACK)
    width, height = screen.get_size()
    center_height = height / 2

    pygame.draw.rect(
        screen,
        Colors.DARKGREY,
        pygame.Rect(0, center_height, width, center_height),
    )

    for lava in lavas:
        lava.draw(screen)
    player.draw(screen)
    player.draw_hud(screen)
    player.hud.draw_overlay(screen, state["phase"])

    pygame.display.flip()


def send_score_to_react(score: int):
    """Send score from pygame to react."""
    if sys.platform == "emscripten":
        import platform  # pylint: disable=import-outside-toplevel

        payload = json.dumps({"type": "GAME_OVER", "score": score})
        platform.window.parent.postMessage(payload, "*")


async def main():
    """Main game loop."""
    screen, clock, state, player, lavas, config = init()
    fps = config.get("fps", 60)

    while state[StateKeys.RUNNING]:
        handle_events(state, player, lavas)
        update(state, player, lavas, screen.get_width())
        draw(screen, state, player, lavas)

        await asyncio.sleep(0)
        state[StateKeys.DT] = clock.tick(fps) / 1000

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
