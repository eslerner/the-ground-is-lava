"""main.py to run main game loop"""

import asyncio
import random
from dataclasses import dataclass, field

import pygame

from config.configs import StartMenuConfig, load_game_config
from config.data_structs import Difficulty, GameStateKey, PlayerCountMode
from controls.device_utils import is_phone_or_tablet_browser
from controls.event_handler import (
    is_start_menu_visible,
    process_pygame_events,
    start_new_game,
)
from entities.flying_lava import create_all_lava_lanes
from entities.player import Player
from network.match import TwoPlayerMatch
from network.page_bridge import WebPageMessenger, create_web_page_transport
from ui.background import VolcanoBackdrop
from ui.rival_ghost import RivalGhost
from ui.rival_panel import RivalStatusPanel
from ui.start_screen import StartScreen


def keep_player_inside_arena(player: Player, arena_width: float):
    """Keep the player's horizontal position within the playable arena width."""
    min_x = player.config.radius
    max_x = arena_width - player.config.radius
    player.pos.x = max(min_x, min(player.pos.x, max_x))


@dataclass
class SceneryAndOverlays:
    """What surrounds the action: the backdrop, the start menu, and in a race
    the rival's status panel and their ghost runner.
    """

    background: VolcanoBackdrop
    menu: StartScreen
    rival: RivalStatusPanel = field(default_factory=RivalStatusPanel)
    ghost: RivalGhost = field(default_factory=RivalGhost)


def create_initial_game_state() -> dict:
    """Loop state for a freshly opened game: running, on the difficulty menu."""
    return {
        GameStateKey.RUNNING: True,
        GameStateKey.DT: 0.0,
        GameStateKey.DIFFICULTY: Difficulty.MID,
        GameStateKey.PLAYER_MODE: PlayerCountMode.SOLO,
        "phase": "START",
    }


def initialize_game():
    """Initial setup of game vars."""
    pygame.init()

    config = load_game_config()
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
        is_mobile=is_phone_or_tablet_browser(),
    )
    lava_rng = random.Random()
    lanes = create_all_lava_lanes(
        screen_width,
        center_height + height_offset * 1.3,
        player.config,
        config,
        lava_rng,
    )

    scene = SceneryAndOverlays(
        VolcanoBackdrop(screen.get_size(), int(center_height)),
        StartScreen(StartMenuConfig()),
    )
    match = TwoPlayerMatch(WebPageMessenger(create_web_page_transport()), lava_rng)
    return (
        screen,
        clock,
        create_initial_game_state(),
        player,
        lanes,
        scene,
        match,
        config,
    )


def sync_with_two_player_lobby(
    state, player, lanes, scene: SceneryAndOverlays, match: TwoPlayerMatch
):
    """Pick up the lobby's latest state; start a race once the lobby starts one."""
    race = match.refresh_lobby_and_take_new_race()
    scene.menu.sync_with_lobby(match.lobby)
    scene.ghost.glide_toward_pose(match.lobby.racing_rival_pose, state[GameStateKey.DT])
    if race is not None:
        start_new_game(state, player, lanes, race.difficulty, PlayerCountMode.DUO)


def update_game_frame(state, player, lanes, arena_width: float, match=None):
    """Update the game based on current phase.

    match (a TwoPlayerMatch, or None offline) hears about scores: the final
    one of every game, and the running one during a two-player race.
    """
    dt = state[GameStateKey.DT]

    if state["phase"] == "GAME_OVER":
        player.hud.update(dt, active_gameplay=False)
        return

    if state["phase"] != "PLAYING":
        player.hud.update(dt, active_gameplay=False)
        return

    player.update(dt)
    keep_player_inside_arena(player, arena_width)
    for lane in lanes:
        lane.update(dt, player)
    player.hud.update(dt, active_gameplay=True)

    if any(lane.hits_player(player) for lane in lanes):
        player.lose_life_and_respawn()
        # Clear every lane so the respawned player isn't hit by lava already
        # waiting at the spawn point when the hurt freeze ends.
        for lane in lanes:
            lane.clear_and_restart()
        if player.lives <= 0:
            state["phase"] = "GAME_OVER"
            player.hud.start_game_over_fade()

    if match is None:
        return
    if state[GameStateKey.PLAYER_MODE] is PlayerCountMode.DUO:
        match.report_progress(player.hud.score, player.lives)
        match.report_pose(player.current_pose(), dt)
    if state["phase"] == "GAME_OVER":
        match.report_game_over(player.hud.score, state[GameStateKey.DIFFICULTY])


def draw_game_frame(screen, state, player, lanes, scene: SceneryAndOverlays):
    """Draw the items and UI overlays on screen."""
    scene.background.draw(screen)

    # Ground lava sits behind the player; flying lava passes in front.
    racing = (
        state[GameStateKey.PLAYER_MODE] is PlayerCountMode.DUO
        and state["phase"] != "START"
    )
    for lane in lanes:
        if not lane.is_drawn_in_front_of_player:
            lane.draw(screen)
    if racing:
        scene.ghost.draw(screen, player.animation.sprites, player.ground_y)
    player.draw(screen)
    for lane in lanes:
        if lane.is_drawn_in_front_of_player:
            lane.draw(screen)
    player.draw_hud(screen)
    player.hud.draw_touch_guides_or_game_over_title(screen, state["phase"])
    if racing:
        scene.rival.draw_rival_status(screen, scene.menu.lobby.rival)
        if state["phase"] == "GAME_OVER":
            scene.rival.draw_race_result(screen, scene.menu.lobby)
    if is_start_menu_visible(state, player):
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


async def run_game_loop():
    """Main game loop."""
    screen, clock, state, player, lanes, scene, match, config = initialize_game()
    fps = config.get("fps", 60)

    while state[GameStateKey.RUNNING]:
        sync_with_two_player_lobby(state, player, lanes, scene, match)
        process_pygame_events(state, player, lanes, scene.menu, match)
        update_game_frame(state, player, lanes, screen.get_width(), match)
        draw_game_frame(screen, state, player, lanes, scene)

        await asyncio.sleep(0)
        state[GameStateKey.DT] = clock.tick(fps) / 1000

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(run_game_loop())
