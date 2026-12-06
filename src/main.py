"""main.py to run main game loop"""

import asyncio
import random
from dataclasses import dataclass, field

import pygame

from config.configs import MenuConfig, load_config
from config.data_structs import Difficulty, PlayerMode, StateKeys
from controls.device_utils import is_phone_device
from controls.event_handler import handle_events, is_menu_open, start_game
from entities.flying_lava import create_hazards
from entities.player import Player
from network.match import TwoPlayerMatch
from network.page_bridge import PageBridge, default_transport
from ui.background import Background
from ui.rival_ghost import RivalGhost
from ui.rival_panel import RivalPanel
from ui.start_screen import StartScreen


def clamp_to_bounds(player: Player, arena_width: float):
    """Keep the player's horizontal position within the playable arena width."""
    min_x = player.config.radius
    max_x = arena_width - player.config.radius
    player.pos.x = max(min_x, min(player.pos.x, max_x))


@dataclass
class Scene:
    """What surrounds the action: the backdrop, the start menu, and in a race
    the rival's status panel and their ghost runner.
    """

    background: Background
    menu: StartScreen
    rival: RivalPanel = field(default_factory=RivalPanel)
    ghost: RivalGhost = field(default_factory=RivalGhost)


def new_game_state() -> dict:
    """Loop state for a freshly opened game: running, on the difficulty menu."""
    return {
        StateKeys.RUNNING: True,
        StateKeys.DT: 0.0,
        StateKeys.DIFFICULTY: Difficulty.MID,
        StateKeys.PLAYER_MODE: PlayerMode.SOLO,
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
    lava_rng = random.Random()
    lanes = create_hazards(
        screen_width,
        center_height + height_offset * 1.3,
        player.config,
        config,
        lava_rng,
    )

    scene = Scene(
        Background(screen.get_size(), int(center_height)),
        StartScreen(MenuConfig()),
    )
    match = TwoPlayerMatch(PageBridge(default_transport()), lava_rng)
    return screen, clock, new_game_state(), player, lanes, scene, match, config


def sync_with_page(state, player, lanes, scene: Scene, match: TwoPlayerMatch):
    """Pick up the lobby's latest state; start a race once the lobby starts one."""
    race = match.poll()
    scene.menu.sync(match.lobby)
    scene.ghost.follow(match.lobby.rival_pose, state[StateKeys.DT])
    if race is not None:
        start_game(state, player, lanes, race.difficulty, PlayerMode.DUO)


def update(state, player, lanes, arena_width: float, match=None):
    """Update the game based on current phase.

    match (a TwoPlayerMatch, or None offline) hears about scores: the final
    one of every game, and the running one during a two-player race.
    """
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

    if match is None:
        return
    if state[StateKeys.PLAYER_MODE] is PlayerMode.DUO:
        match.report_progress(player.hud.score, player.lives)
        match.report_pose(player.pose(), dt)
    if state["phase"] == "GAME_OVER":
        match.report_game_over(player.hud.score, state[StateKeys.DIFFICULTY])


def draw(screen, state, player, lanes, scene: Scene):
    """Draw the items and UI overlays on screen."""
    scene.background.draw(screen)

    # Ground lava sits behind the player; flying lava passes in front.
    racing = (
        state[StateKeys.PLAYER_MODE] is PlayerMode.DUO and state["phase"] != "START"
    )
    for lane in lanes:
        if not lane.drawn_over_player:
            lane.draw(screen)
    if racing:
        scene.ghost.draw(screen, player.anim.sprites, player.ground_y)
    player.draw(screen)
    for lane in lanes:
        if lane.drawn_over_player:
            lane.draw(screen)
    player.draw_hud(screen)
    player.hud.draw_overlay(screen, state["phase"])
    if racing:
        scene.rival.draw_status(screen, scene.menu.lobby.rival)
        if state["phase"] == "GAME_OVER":
            scene.rival.draw_result(screen, scene.menu.lobby)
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


async def main():
    """Main game loop."""
    screen, clock, state, player, lanes, scene, match, config = init()
    fps = config.get("fps", 60)

    while state[StateKeys.RUNNING]:
        sync_with_page(state, player, lanes, scene, match)
        handle_events(state, player, lanes, scene.menu, match)
        update(state, player, lanes, screen.get_width(), match)
        draw(screen, state, player, lanes, scene)

        await asyncio.sleep(0)
        state[StateKeys.DT] = clock.tick(fps) / 1000

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
