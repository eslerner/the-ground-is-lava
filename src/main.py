"""main.py to run main game loop"""

import asyncio
import json
import sys
from dataclasses import dataclass

import pygame

from config.configs import MenuConfig, load_config
from config.data_structs import Difficulty, StateKeys
from controls.device_utils import is_phone_device
from controls.event_handler import handle_events, is_menu_open
from entities.flying_lava import create_hazards
from entities.player import Player
from ui.background import Background
from ui.difficulty_menu import DifficultyMenu


def clamp_to_bounds(player: Player, arena_width: float):
    """Keep the player's horizontal position within the playable arena width."""
    min_x = player.config.radius
    max_x = arena_width - player.config.radius
    player.pos.x = max(min_x, min(player.pos.x, max_x))


@dataclass
class Scene:
    """What surrounds the action: the painted backdrop and the difficulty menu."""

    background: Background
    menu: DifficultyMenu


def new_game_state() -> dict:
    """Loop state for a freshly opened game: running, on the difficulty menu."""
    return {
        StateKeys.RUNNING: True,
        StateKeys.DT: 0.0,
        StateKeys.DIFFICULTY: Difficulty.MID,
        "phase": "START",
    }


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
    lanes = create_hazards(
        screen_width, center_height + height_offset * 1.3, player.config, config
    )

    scene = Scene(
        Background(screen.get_size(), int(center_height)),
        DifficultyMenu(MenuConfig()),
    )
    return screen, clock, new_game_state(), player, lanes, scene, config


def update(state, player, lanes, arena_width: float):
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
    for lane in lanes:
        lane.update(dt, player)
    player.hud.update(dt, active_gameplay=True)

    if any(lane.check_collision(player) for lane in lanes):
        player.take_hit()
        # Clear every lane so the respawned player isn't hit by lava already
        # waiting at the spawn point when the hurt freeze ends.
        for lane in lanes:
            lane.reset()
        if player.lives <= 0:
            state["phase"] = "GAME_OVER"
            player.hud.trigger_game_over()
            send_score_to_react(player.hud.score, state[StateKeys.DIFFICULTY])


def draw(screen, state, player, lanes, scene: Scene):
    """Draw the items and UI overlays on screen."""
    scene.background.draw(screen)

    # Ground lava sits behind the player; flying lava passes in front.
    for lane in lanes:
        if not lane.drawn_over_player:
            lane.draw(screen)
    player.draw(screen)
    for lane in lanes:
        if lane.drawn_over_player:
            lane.draw(screen)
    player.draw_hud(screen)
    player.hud.draw_overlay(screen, state["phase"])
    if is_menu_open(state, player):
        scene.menu.draw(
            screen,
            is_mobile=player.is_mobile,
            controls_hint=(
                player.hud.touch_hints.config.controls_text
                if player.is_mobile
                else None
            ),
        )

    pygame.display.flip()


def game_over_message(score: int, difficulty: Difficulty) -> str:
    """JSON message telling the React page a game ended, and at which difficulty.

    The page keeps a separate high score for each difficulty.
    """
    return json.dumps(
        {"type": "GAME_OVER", "score": score, "difficulty": difficulty.value}
    )


def send_score_to_react(score: int, difficulty: Difficulty):
    """Send the final score and its difficulty from pygame to react."""
    if sys.platform == "emscripten":
        import platform  # pylint: disable=import-outside-toplevel

        payload = game_over_message(score, difficulty)
        platform.window.parent.postMessage(payload, "*")


async def main():
    """Main game loop."""
    screen, clock, state, player, lanes, scene, config = init()
    fps = config.get("fps", 60)

    while state[StateKeys.RUNNING]:
        handle_events(state, player, lanes, scene.menu)
        update(state, player, lanes, screen.get_width())
        draw(screen, state, player, lanes, scene)

        await asyncio.sleep(0)
        state[StateKeys.DT] = clock.tick(fps) / 1000

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
