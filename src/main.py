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
    lava = Lava(screen_width, center_height + height_offset * 1.3, config)

    state = {
        StateKeys.RUNNING: True,
        StateKeys.DT: 0.0,
        "phase": "START",
    }

    return screen, clock, state, player, lava, config


def update(state, player, lava, arena_width: float):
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
    lava.update(dt, player)
    player.hud.update(dt, active_gameplay=True)

    if lava.check_collision(player):
        player.take_hit()
        lava.reset()
        if player.lives <= 0:
            state["phase"] = "GAME_OVER"
            player.hud.trigger_game_over()
            send_score_to_react(player.hud.score)


def draw(screen, state, player, lava):
    """Draw the items and UI overlays on screen."""
    screen.fill(Colors.BLACK)
    width, height = screen.get_size()
    center_height = height / 2

    pygame.draw.rect(
        screen,
        Colors.DARKGREY,
        pygame.Rect(0, center_height, width, center_height),
    )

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
    screen, clock, state, player, lava, config = init()
    fps = config.get("fps", 60)

    while state[StateKeys.RUNNING]:
        handle_events(state, player, lava)
        update(state, player, lava, screen.get_width())
        draw(screen, state, player, lava)

        await asyncio.sleep(0)
        state[StateKeys.DT] = clock.tick(fps) / 1000

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
