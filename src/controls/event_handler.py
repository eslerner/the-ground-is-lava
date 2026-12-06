"""Module to handle events in the game loop."""

import pygame

from config.data_structs import Difficulty, GameStateKey, PlayerCountMode
from controls.device_utils import is_finger_down_event
from network.match import TwoPlayerMatch
from ui.start_screen import (
    ChangePlayerCountAction,
    CopyInviteLinkAction,
    JoinFriendsGameAction,
    StartScreen,
    StartSoloGameAction,
    ToggleReadyAction,
)


def is_start_menu_visible(state, player) -> bool:
    """The start menu shows at the start and once Game Over has faded."""
    return state["phase"] == "START" or (
        state["phase"] == "GAME_OVER" and player.hud.game_over_timer <= 0
    )


def process_pygame_events(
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
            and not menu.is_join_pad_open
        ):
            state[GameStateKey.RUNNING] = False
            return

        if state["phase"] == "PLAYING":
            player.handle_gameplay_input(event)
            continue

        if is_finger_down_event(event):
            player.switch_to_touch_controls()
        if not is_start_menu_visible(state, player):
            continue

        carry_out_start_menu_action(
            state, player, lanes, menu.handle_event(event), match
        )


def carry_out_start_menu_action(
    state,
    player,
    lanes,
    action: (
        StartSoloGameAction
        | ChangePlayerCountAction
        | ToggleReadyAction
        | JoinFriendsGameAction
        | CopyInviteLinkAction
        | None
    ),
    match: TwoPlayerMatch | None,
):
    """Carry out what the player picked on the start menu.

    A 1 player game starts at once. Everything else goes to the lobby, which
    each action knows how to ask (a race only starts when the lobby says so,
    for both players together). Offline (match is None) only 1 player works.
    """
    if isinstance(action, StartSoloGameAction):
        start_new_game(state, player, lanes, action.difficulty)
    elif action is not None and match is not None:
        action.send_to_lobby(match)


def start_new_game(
    state,
    player,
    lanes,
    difficulty: Difficulty,
    mode: PlayerCountMode = PlayerCountMode.SOLO,
):
    """Begin a fresh game at the chosen difficulty, alone or as a race."""
    state[GameStateKey.DIFFICULTY] = difficulty
    state[GameStateKey.PLAYER_MODE] = mode
    player.reset_for_new_game()
    for lane in lanes:
        lane.set_difficulty(difficulty)
    state["phase"] = "PLAYING"
