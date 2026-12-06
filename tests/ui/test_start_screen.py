"""Unit tests for the start screen's 1/2 player toggle and two-player READY UP."""

import pygame
import pytest

from config.data_structs import (
    Difficulty,
    LobbyButton,
    LobbyPhase,
    LobbyRole,
    PlayerCountMode,
    PygameColorName,
)
from network.lobby import LobbySnapshot
from tests.events import click, key, tap, typed
from ui.start_screen import (
    ChangePlayerCountAction,
    CopyInviteLinkAction,
    JoinFriendsGameAction,
    StartScreen,
    StartSoloGameAction,
    ToggleReadyAction,
)

WIDTH = 1280


@pytest.fixture(name="menu")
def fixture_menu(config) -> StartScreen:
    """A start screen on a fresh 1280x720 display."""
    del config  # only needed to start pygame
    return StartScreen()


def _duo(menu: StartScreen, phase: LobbyPhase = LobbyPhase.WAITING) -> StartScreen:
    menu.handle_event(key(pygame.K_TAB))
    menu.sync_with_lobby(LobbySnapshot(role=LobbyRole.HOST, phase=phase, code="ABC234"))
    return menu


def _ready_center(menu: StartScreen):
    return menu.lobby_panel.buttons.button_rects(WIDTH)[0].center


def _mode_center(menu: StartScreen, mode: PlayerCountMode):
    return menu.mode_toggle.button_rects(WIDTH)[menu.modes.index(mode)].center


def test_opens_on_one_player(menu):
    """Nothing changes for players who never touch the toggle."""
    assert menu.player_count_mode is PlayerCountMode.SOLO


def test_one_player_starts_as_soon_as_a_difficulty_is_picked(menu):
    """1 player keeps the old behaviour: picking a difficulty starts."""
    assert menu.handle_event(key(pygame.K_1)) == StartSoloGameAction(Difficulty.EASY)
    assert menu.handle_event(key(pygame.K_LEFT)) is None


def test_tab_toggles_between_one_and_two_players(menu):
    """TAB flips the mode, and reports each change."""
    assert menu.handle_event(key(pygame.K_TAB)) == ChangePlayerCountAction(
        PlayerCountMode.DUO
    )
    assert menu.player_count_mode is PlayerCountMode.DUO
    assert menu.handle_event(key(pygame.K_TAB)) == ChangePlayerCountAction(
        PlayerCountMode.SOLO
    )


@pytest.mark.parametrize("press", [click, tap])
def test_clicking_or_tapping_the_toggle_picks_a_mode(menu, press):
    """The toggle buttons pick their mode; picking the current one is a no-op."""
    assert menu.handle_event(press(_mode_center(menu, PlayerCountMode.SOLO))) is None
    assert menu.handle_event(press(_mode_center(menu, PlayerCountMode.DUO))) == (
        ChangePlayerCountAction(PlayerCountMode.DUO)
    )


def test_two_players_picking_a_difficulty_only_selects_it(menu):
    """In 2 player mode a difficulty doesn't start anything by itself."""
    _duo(menu, LobbyPhase.READY)
    assert menu.handle_event(key(pygame.K_3)) is None
    assert menu.selected_difficulty is Difficulty.HARD


@pytest.mark.parametrize(
    "phase",
    [LobbyPhase.UNAVAILABLE, LobbyPhase.IDLE, LobbyPhase.CONNECTING]
    + [LobbyPhase.WAITING, LobbyPhase.RACING, LobbyPhase.ERROR],
)
def test_ready_up_does_nothing_until_both_players_are_in(menu, phase):
    """READY UP and SPACE are ignored while waiting for the other player."""
    _duo(menu, phase)
    assert menu.handle_event(key(pygame.K_SPACE)) is None
    assert menu.handle_event(click(_ready_center(menu))) is None


@pytest.mark.parametrize("phase", [LobbyPhase.READY, LobbyPhase.RIVAL_READY])
@pytest.mark.parametrize("press", ["space", "click", "tap"])
def test_ready_up_once_both_players_are_in(menu, press, phase):
    """With both players in, READY UP readies up at the selected difficulty."""
    _duo(menu, phase)
    menu.handle_event(key(pygame.K_1))
    event = {
        "space": key(pygame.K_SPACE),
        "click": click(_ready_center(menu)),
        "tap": tap(_ready_center(menu)),
    }[press]
    assert menu.handle_event(event) == ToggleReadyAction(True, Difficulty.EASY)


@pytest.mark.parametrize("press", ["space", "click"])
def test_pressing_ready_up_again_unreadies(menu, press):
    """Changed your mind? READY! pressed again takes it back."""
    _duo(menu, LobbyPhase.YOU_READY)
    event = key(pygame.K_SPACE) if press == "space" else click(_ready_center(menu))
    assert menu.handle_event(event) == ToggleReadyAction(False, Difficulty.MID)


def test_joining_a_game_switches_to_two_players(menu):
    """Opening an invite link (guest role) shows the two-player screen."""
    menu.sync_with_lobby(
        LobbySnapshot(role=LobbyRole.GUEST, phase=LobbyPhase.CONNECTING, code="X")
    )
    assert menu.player_count_mode is PlayerCountMode.DUO


def test_a_guest_can_still_switch_back_to_one_player(menu):
    """Only the moment of joining forces 2 players, not every later frame."""
    guest = LobbySnapshot(role=LobbyRole.GUEST, phase=LobbyPhase.READY)
    menu.sync_with_lobby(guest)
    menu.handle_event(key(pygame.K_TAB))
    menu.sync_with_lobby(guest)
    assert menu.player_count_mode is PlayerCountMode.SOLO


def test_hosting_never_changes_the_mode_by_itself(menu):
    """A host snapshot leaves the toggle as the player set it."""
    menu.sync_with_lobby(LobbySnapshot(role=LobbyRole.HOST, phase=LobbyPhase.WAITING))
    assert menu.player_count_mode is PlayerCountMode.SOLO


def _has_white(screen: pygame.Surface, y: int) -> bool:
    row = screen.subsurface(pygame.Rect(0, y - 12, WIDTH, 24))
    return pygame.mask.from_threshold(row, (255, 255, 255), (1, 1, 1, 255)).count() > 0


def _color_at(screen: pygame.Surface, pos) -> tuple[int, int, int]:
    return tuple(screen.get_at(pos))[:3]


def test_one_player_screen_shows_hints_not_the_lobby(menu):
    """1 player: hint lines under the difficulties, no READY UP button."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    menu.draw(screen, is_mobile=False)
    layout = menu.config.layout
    assert _has_white(screen, layout.modes.center_y)
    assert _has_white(screen, layout.hint_y)
    start = menu.lobby_panel.buttons.button_rects(WIDTH)[0]
    assert _color_at(screen, (start.left + 1, start.centery)) == (0, 0, 0)


def test_waiting_screen_greys_out_ready_up(menu):
    """2 players, alone in the lobby: status line shown, READY UP is grey."""
    _duo(menu, LobbyPhase.WAITING)
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    menu.draw(screen, is_mobile=True)
    start = menu.lobby_panel.buttons.button_rects(WIDTH)[0]
    assert _has_white(screen, menu.config.layout.status_y)
    assert (
        _color_at(screen, (start.left + 1, start.centery))
        == tuple(pygame.Color(PygameColorName.GREY))[:3]
    )


def test_ready_button_lights_up_once_you_are_ready(menu):
    """Readied up: READY! is highlighted."""
    _duo(menu, LobbyPhase.YOU_READY)
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    menu.draw(screen, is_mobile=False)
    start = menu.lobby_panel.buttons.button_rects(WIDTH)[0]
    assert (
        _color_at(screen, (start.left + 10, start.centery))
        == menu.config.layout.difficulties.highlight_color
    )


def _button_center(menu: StartScreen, button: LobbyButton):
    return menu.lobby_panel.buttons.button_rects(WIDTH)[button].center


@pytest.mark.parametrize("press", ["button", "key"])
def test_join_a_game_opens_the_code_pad(menu, press):
    """JOIN A GAME (or J) opens the pad, which takes keys from then on."""
    _duo(menu)
    event = click(_button_center(menu, LobbyButton.JOIN))
    menu.handle_event(event if press == "button" else key(pygame.K_j))
    assert menu.is_join_pad_open


def test_a_typed_code_joins_that_game(menu):
    """Typing all six characters and pressing ENTER asks to join."""
    _duo(menu)
    menu.handle_event(key(pygame.K_j))
    for char in "abc234":
        assert menu.handle_event(typed(char)) is None
    assert menu.handle_event(key(pygame.K_RETURN)) == JoinFriendsGameAction("ABC234")
    assert not menu.is_join_pad_open


def test_number_keys_type_into_the_pad_not_the_difficulty(menu):
    """While the pad is open, 2 is a character, not MID."""
    _duo(menu)
    menu.handle_event(key(pygame.K_3))
    menu.handle_event(key(pygame.K_j))
    menu.handle_event(typed("2"))
    assert menu.join_pad.code == "2"
    assert menu.selected_difficulty is Difficulty.HARD


def test_copy_link_asks_for_an_invite(menu):
    """A host with a code can copy an invite link."""
    _duo(menu)
    assert menu.handle_event(click(_button_center(menu, LobbyButton.COPY))) == (
        CopyInviteLinkAction()
    )


def test_copy_link_does_nothing_without_a_code(menu):
    """No code yet (still connecting): COPY LINK is disabled."""
    menu.handle_event(key(pygame.K_TAB))
    menu.sync_with_lobby(
        LobbySnapshot(role=LobbyRole.HOST, phase=LobbyPhase.CONNECTING)
    )
    assert menu.handle_event(click(_button_center(menu, LobbyButton.COPY))) is None


def test_joining_closes_the_pad(menu):
    """Once the page reports the join, the pad gets out of the way."""
    _duo(menu)
    menu.handle_event(key(pygame.K_j))
    menu.sync_with_lobby(
        LobbySnapshot(role=LobbyRole.GUEST, phase=LobbyPhase.CONNECTING)
    )
    assert not menu.is_join_pad_open


def test_open_pad_is_drawn_over_the_menu(menu):
    """The pad dims everything behind it."""
    _duo(menu, LobbyPhase.READY)
    screen = pygame.display.get_surface()
    menu.handle_event(key(pygame.K_j))
    screen.fill((200, 200, 200))
    menu.draw(screen, is_mobile=False)
    assert _color_at(screen, (5, 700))[0] < 60
