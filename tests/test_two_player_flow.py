"""Unit tests for a two-player race running through the game loop."""

import random

import pygame
import pytest

from config.data_structs import Difficulty, GameStateKey, LobbyRole, PlayerCountMode
from controls.event_handler import carry_out_start_menu_action, process_pygame_events
from entities.lava import create_ground_lava_lanes
from entities.player import Player
from main import (
    SceneryAndOverlays,
    create_initial_game_state,
    draw_game_frame,
    sync_with_two_player_lobby,
    update_game_frame,
)
from network.match import TwoPlayerMatch
from network.page_bridge import WebPageMessenger
from tests.events import key, typed
from ui.background import VolcanoBackdrop
from ui.start_screen import (
    ChangePlayerCountAction,
    CopyInviteLinkAction,
    JoinFriendsGameAction,
    StartScreen,
    StartSoloGameAction,
    ToggleReadyAction,
)


class RecordingPanels:
    """Stands in for the rival panel and ghost; records what main.draw asks."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def draw_rival_status(self, screen, rival) -> None:
        """Record a status draw."""
        del screen, rival
        self.calls.append("status")

    def draw_race_result(self, screen, lobby) -> None:
        """Record a result draw."""
        del screen, lobby
        self.calls.append("result")

    def draw(self, screen, sprites, ground_y) -> None:
        """Record a ghost draw."""
        del screen, sprites, ground_y
        self.calls.append("ghost")


@pytest.fixture(name="game")
def fixture_game(config, page):
    """Player, lanes, scene, match and state, as main.init() makes them."""
    player = Player(640.0, 478.0, config)
    lanes = create_ground_lava_lanes(1280, 514.0, config, random.Random(0))
    match = TwoPlayerMatch(WebPageMessenger(page), random.Random(0))
    scene = SceneryAndOverlays(VolcanoBackdrop((1280, 720), 360), StartScreen())
    return player, lanes, scene, match, create_initial_game_state()


def _race_started(page, game, **rival) -> None:
    """Have the lobby start a HARD race and let the game pick it up."""
    player, lanes, scene, match, state = game
    page.set_lobby(role="host", status="ready")
    sync_with_two_player_lobby(state, player, lanes, scene, match)
    page.set_lobby(
        role="host",
        status="racing",
        start={"id": "race-1", "seed": 5, "difficulty": "hard"},
        rival=rival or None,
    )
    sync_with_two_player_lobby(state, player, lanes, scene, match)
    page.posted.clear()


def _sent(page, *types: str) -> list[dict]:
    return [m for m in page.posted if m["type"] in types]


def test_new_games_are_one_player():
    """A fresh game state is 1 player."""
    assert create_initial_game_state()[GameStateKey.PLAYER_MODE] is PlayerCountMode.SOLO


def test_one_player_start_begins_at_once(game):
    """1 player starts the game straight away, with or without a lobby."""
    player, lanes, _, match, state = game
    carry_out_start_menu_action(
        state, player, lanes, StartSoloGameAction(Difficulty.EASY), match
    )
    assert state["phase"] == "PLAYING"
    assert state[GameStateKey.DIFFICULTY] is Difficulty.EASY
    assert state[GameStateKey.PLAYER_MODE] is PlayerCountMode.SOLO


def test_ready_up_tells_the_lobby_and_waits(page, game):
    """READY UP tells the lobby; nothing starts until it starts the race."""
    player, lanes, _, match, state = game
    carry_out_start_menu_action(
        state, player, lanes, ToggleReadyAction(True, Difficulty.HARD), match
    )
    assert state["phase"] == "START"
    assert page.posted == [{"type": "READY", "ready": True, "difficulty": "hard"}]


def test_mode_changes_go_to_the_lobby(page, game):
    """Switching to 2 players asks the page for a lobby."""
    player, lanes, _, match, state = game
    carry_out_start_menu_action(
        state, player, lanes, ChangePlayerCountAction(PlayerCountMode.DUO), match
    )
    assert page.posted == [{"type": "PLAYER_MODE", "players": 2}]


@pytest.mark.parametrize(
    "action",
    [
        ToggleReadyAction(True, Difficulty.MID),
        ChangePlayerCountAction(PlayerCountMode.DUO),
    ],
)
def test_without_a_lobby_two_player_choices_do_nothing(game, action):
    """With no connection (match=None) only 1 player games can start."""
    player, lanes, _, _, state = game
    carry_out_start_menu_action(state, player, lanes, action, None)
    assert state["phase"] == "START"


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        (JoinFriendsGameAction("ABC234"), {"type": "JOIN", "code": "ABC234"}),
        (CopyInviteLinkAction(), {"type": "COPY_INVITE"}),
    ],
)
def test_join_and_copy_go_to_the_page(page, game, action, expected):
    """Joining a friend and copying an invite are asked of the page."""
    player, lanes, _, match, state = game
    carry_out_start_menu_action(state, player, lanes, action, match)
    assert page.posted == [expected]


def _send_events(game, *events) -> None:
    player, lanes, scene, match, state = game
    pygame.event.clear()
    for event in events:
        pygame.event.post(event)
    process_pygame_events(state, player, lanes, scene.menu, match)


def test_tab_on_the_menu_reaches_the_page(page, game):
    """The full event path: TAB on the start menu posts the new mode."""
    _send_events(game, key(pygame.K_TAB))
    assert page.posted == [{"type": "PLAYER_MODE", "players": 2}]


def test_escape_closes_the_code_pad_instead_of_quitting(page, game):
    """While typing a code, ESC cancels the pad; after that it quits as before."""
    *_, scene, _, state = game
    _send_events(game, key(pygame.K_TAB), key(pygame.K_j), key(pygame.K_ESCAPE))
    assert state[GameStateKey.RUNNING]
    assert not scene.menu.is_join_pad_open
    _send_events(game, key(pygame.K_ESCAPE))
    assert not state[GameStateKey.RUNNING]
    del page


def test_code_typed_in_the_game_joins_through_the_page(page, game):
    """The whole path: open the pad, type the code, ENTER."""
    _send_events(
        game,
        key(pygame.K_TAB),
        key(pygame.K_j),
        *[typed(c) for c in "ABC234"],
        key(pygame.K_RETURN),
    )
    assert page.posted[-1] == {"type": "JOIN", "code": "ABC234"}


def test_lobby_start_begins_the_race_for_this_player(page, game):
    """When the lobby starts a race, this game starts it at the race's settings."""
    _, lanes, scene, _, state = game
    _race_started(page, game)
    assert state["phase"] == "PLAYING"
    assert state[GameStateKey.DIFFICULTY] is Difficulty.HARD
    assert state[GameStateKey.PLAYER_MODE] is PlayerCountMode.DUO
    assert scene.menu.lobby.role is LobbyRole.HOST
    assert all(lane.config is lane.presets[Difficulty.HARD] for lane in lanes)


def test_ghost_follows_the_rivals_pose(page, game):
    """Each sync moves the ghost to where the page says the rival is."""
    *_, scene, _, _ = game
    _race_started(page, game, score=0, lives=3, pose={"x": 200, "z": 10})
    assert scene.ghost.displayed_pose.x == 200.0
    _race_started(page, game, score=0, lives=3, finished=True, pose={"x": 200})
    assert scene.ghost.displayed_pose is None, "No ghost once the rival is out"


def test_race_progress_is_reported_while_playing(page, game):
    """Each frame of a race sends the score and lives, if they changed."""
    player, lanes, _, match, state = game
    _race_started(page, game)
    state[GameStateKey.DT] = 0.0
    update_game_frame(state, player, lanes, 1280.0, match)
    update_game_frame(state, player, lanes, 1280.0, match)
    assert _sent(page, "PROGRESS") == [{"type": "PROGRESS", "score": 0, "lives": 3}]


def test_runner_pose_is_reported_while_playing(page, game):
    """The rival gets this player's pose, so they can watch the runner."""
    player, lanes, _, match, state = game
    _race_started(page, game)
    update_game_frame(state, player, lanes, 1280.0, match)
    assert _sent(page, "POSE") == [
        {"type": "POSE", "pose": player.current_pose().to_json_dict()}
    ]


def test_losing_a_race_reports_progress_then_the_final_score(page, game):
    """The last hit sends lives 0, then the GAME_OVER with the race difficulty."""
    player, lanes, _, match, state = game
    _race_started(page, game)
    player.hud.lives = 1
    lava = lanes[0].spawn_next_lava()
    lava.x = player.pos.x - lava.rect.width / 2
    lava.rect.x = int(lava.x)
    update_game_frame(state, player, lanes, 1280.0, match)
    assert state["phase"] == "GAME_OVER"
    assert _sent(page, "PROGRESS", "GAME_OVER") == [
        {"type": "PROGRESS", "score": 0, "lives": 0},
        {"type": "GAME_OVER", "score": 0, "difficulty": "hard"},
    ]


@pytest.mark.parametrize(
    ("mode", "phase", "expected"),
    [
        (PlayerCountMode.SOLO, "PLAYING", []),
        (PlayerCountMode.DUO, "START", []),
        (PlayerCountMode.DUO, "PLAYING", ["ghost", "status"]),
        (PlayerCountMode.DUO, "GAME_OVER", ["ghost", "status", "result"]),
    ],
)
def test_rival_is_drawn_only_during_a_race(game, mode, phase, expected):
    """In a race the rival's ghost and progress show; the result once this
    player is out. The ghost is drawn behind this player's runner.
    """
    player, lanes, scene, _, state = game
    state.update({GameStateKey.PLAYER_MODE: mode, "phase": phase})
    screen = pygame.display.get_surface()
    panels = RecordingPanels()
    draw_game_frame(
        screen,
        state,
        player,
        lanes,
        SceneryAndOverlays(scene.background, scene.menu, panels, panels),
    )
    assert panels.calls == expected
