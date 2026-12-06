"""Module to handle events in the game loop."""

import pygame

from config.data_structs import Difficulty, PlayerMode, StateKeys
from controls.device_utils import is_touch_event
from network.match import TwoPlayerMatch
from ui.start_screen import (
    ChangeMode,
    CopyInvite,
    JoinGame,
    ReadyUp,
    StartGame,
    StartScreen,
)


def is_menu_open(state, player) -> bool:
    """The start menu shows at the start and once Game Over has faded."""
    return state["phase"] == "START" or (
        state["phase"] == "GAME_OVER" and player.hud.game_over_timer <= 0
    )


def handle_events(
    state, player, lanes, menu: StartScreen, match: TwoPlayerMatch | None = None
):
    """Route Pygame events based on the current game phase.

    match is the two-player connection; without one (None) only 1 player
    games can start.
    """
    for event in pygame.event.get():
        if event.type == pygame.QUIT or (
            event.type == pygame.KEYDOWN
            and event.key == pygame.K_ESCAPE
            and not menu.typing
        ):
            state[StateKeys.RUNNING] = False
            return

        if state["phase"] == "PLAYING":
            player.handle_event(event)
            continue

        if is_touch_event(event):
            player.enable_mobile_mode()
        if not is_menu_open(state, player):
            continue

        apply_menu_action(state, player, lanes, menu.handle_event(event), match)


def apply_menu_action(
    state,
    player,
    lanes,
    action: StartGame | ChangeMode | ReadyUp | JoinGame | CopyInvite | None,
    match: TwoPlayerMatch | None,
):
    """Carry out what the player picked on the start menu.

    A 1 player game starts at once. Everything else goes to the lobby, which
    each action knows how to ask (a race only starts when the lobby says so,
    for both players together). Offline (match is None) only 1 player works.
    """
    if isinstance(action, StartGame):
        start_game(state, player, lanes, action.difficulty)
    elif action is not None and match is not None:
        action.send(match)


def start_game(
    state, player, lanes, difficulty: Difficulty, mode: PlayerMode = PlayerMode.SOLO
):
    """Begin a fresh game at the chosen difficulty, alone or as a race."""
    state[StateKeys.DIFFICULTY] = difficulty
    state[StateKeys.PLAYER_MODE] = mode
    player.reset()
    for lane in lanes:
        lane.set_difficulty(difficulty)
    state["phase"] = "PLAYING"
