"""Unit tests for mobile controls: tap to start/jump and no crouching."""

import os
from collections import defaultdict

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
import pytest

from configs import load_config
from data_structs import StateKeys
from event_handler import handle_events
from lava import LavaLane, create_lanes
from player import Player


def _held_keys(*held: int) -> defaultdict:
    """Stand-in for pygame.key.get_pressed() with a chosen set of held keys."""
    return defaultdict(bool, {key: True for key in held})


def _finger(event_type: int, x: float = 0.5, finger_id: int = 0):
    return pygame.event.Event(event_type, x=x, y=0.5, finger_id=finger_id)


def _finger_down(x: float = 0.5, finger_id: int = 0) -> pygame.event.Event:
    return _finger(pygame.FINGERDOWN, x, finger_id)


def _mouse_click(*, touch: bool = False) -> pygame.event.Event:
    return pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, button=1, pos=(10, 10), touch=touch
    )


def _mouse_release() -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(10, 10))


@pytest.fixture(name="config")
def fixture_config() -> dict:
    """Initialize headless Pygame and load the game config."""
    pygame.init()
    pygame.display.set_mode((1280, 720))  # Required for .convert_alpha()
    pygame.event.clear()
    return load_config()


def _make_player(config: dict, *, is_mobile: bool) -> Player:
    return Player(640.0, 500.0, config, is_mobile=is_mobile)


def _post_and_handle(
    state: dict, player: Player, lanes: list[LavaLane], *events
) -> None:
    pygame.event.clear()
    for event in events:
        pygame.event.post(event)
    handle_events(state, player, lanes)


def _state(phase: str) -> dict:
    return {StateKeys.RUNNING: True, StateKeys.DT: 0.0, "phase": phase}


def test_mobile_tap_makes_player_jump(config):
    """On mobile, tapping the screen (press then release) makes the player jump."""
    player = _make_player(config, is_mobile=True)
    player.handle_event(_finger_down())
    assert not player.jump.is_jumping, "Jump waits until the finger lifts"
    player.handle_event(_finger(pygame.FINGERUP))
    assert player.jump.is_jumping


def test_mobile_mouse_tap_makes_player_jump(config):
    """If the browser only sends mouse events for touches, a tap still jumps."""
    player = _make_player(config, is_mobile=True)
    player.handle_event(_mouse_click())
    player.handle_event(_mouse_release())
    assert player.jump.is_jumping


def test_drag_right_moves_player_right(config, monkeypatch):
    """Holding and dragging right moves the player right, without jumping."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    start_x = player.pos.x
    player.handle_event(_finger_down(0.5))
    player.handle_event(_finger(pygame.FINGERMOTION, 0.6))
    player.update(0.1)
    assert player.pos.x > start_x

    player.handle_event(_finger(pygame.FINGERUP, 0.6))
    assert not player.jump.is_jumping, "A drag is not a tap"
    moved_x = player.pos.x
    player.update(0.1)
    assert player.pos.x == moved_x, "Player stops when the finger lifts"


def test_drag_left_moves_player_left(config, monkeypatch):
    """Holding and dragging left moves the player left."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    start_x = player.pos.x
    player.handle_event(_finger_down(0.5))
    player.handle_event(_finger(pygame.FINGERMOTION, 0.4))
    player.update(0.1)
    assert player.pos.x < start_x


def test_mouse_drag_moves_player_on_mobile(config, monkeypatch):
    """Browsers that report touches as mouse events can still drag to move."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    start_x = player.pos.x
    player.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(640, 360))
    )
    player.handle_event(
        pygame.event.Event(pygame.MOUSEMOTION, pos=(400, 360), buttons=(1, 0, 0))
    )
    player.update(0.1)
    assert player.pos.x < start_x


def test_desktop_mouse_drag_does_not_move(config, monkeypatch):
    """On desktop, dragging the mouse does not move the player."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=False)
    start_x = player.pos.x
    player.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(640, 360))
    )
    player.handle_event(
        pygame.event.Event(pygame.MOUSEMOTION, pos=(1000, 360), buttons=(1, 0, 0))
    )
    player.update(0.1)
    assert player.pos.x == start_x


def test_tap_with_second_finger_jumps_while_dragging(config, monkeypatch):
    """One thumb steers while the other taps to jump."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    start_x = player.pos.x
    player.handle_event(_finger_down(0.2, finger_id=0))
    player.handle_event(_finger(pygame.FINGERMOTION, 0.3, finger_id=0))
    player.handle_event(_finger_down(0.8, finger_id=1))
    player.handle_event(_finger(pygame.FINGERUP, 0.8, finger_id=1))
    assert player.jump.is_jumping
    player.update(0.1)
    assert player.pos.x > start_x


def test_finger_lifted_while_hurt_stops_movement(config, monkeypatch):
    """Lifting a finger during the hurt flash doesn't leave the player moving."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    player.handle_event(_finger_down(0.5))
    player.handle_event(_finger(pygame.FINGERMOTION, 0.7))
    player.take_hit()
    player.handle_event(_finger(pygame.FINGERUP, 0.7))
    player.hurt_state.is_hurt = False

    start_x = player.pos.x
    player.update(0.1)
    assert player.pos.x == start_x


def test_finger_touch_switches_desktop_player_to_mobile(config):
    """If detection missed a phone, the first touch switches to mobile and jumps."""
    player = _make_player(config, is_mobile=False)
    player.handle_event(_finger_down())
    assert player.is_mobile
    assert player.hud.is_mobile
    player.handle_event(_finger(pygame.FINGERUP))
    assert player.jump.is_jumping


def test_desktop_mouse_click_does_not_jump(config):
    """On desktop, clicking the mouse does not jump (W does)."""
    player = _make_player(config, is_mobile=False)
    player.handle_event(_mouse_click())
    assert not player.jump.is_jumping
    player.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w))
    assert player.jump.is_jumping


def test_mobile_player_cannot_crouch(config, monkeypatch):
    """Holding S does not crouch on mobile, and the player can still move."""
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: _held_keys(pygame.K_s))
    player = _make_player(config, is_mobile=True)
    player.update(1 / 60)
    assert not player.anim.is_crouching

    monkeypatch.setattr(
        pygame.key, "get_pressed", lambda: _held_keys(pygame.K_s, pygame.K_d)
    )
    start_x = player.pos.x
    player.update(1 / 60)
    assert not player.anim.is_crouching
    assert player.pos.x > start_x


def test_desktop_player_can_still_crouch(config, monkeypatch):
    """Holding S still crouches on desktop."""
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: _held_keys(pygame.K_s))
    player = _make_player(config, is_mobile=False)
    player.update(1 / 60)
    assert player.anim.is_crouching


def test_tap_starts_game_on_mobile(config):
    """Tapping the start screen begins the game on mobile."""
    player = _make_player(config, is_mobile=True)
    lanes = create_lanes(1280, 500.0, config)
    state = _state("START")
    _post_and_handle(state, player, lanes, _mouse_click())
    assert state["phase"] == "PLAYING"


def test_first_touch_on_start_screen_enables_mobile_and_starts(config):
    """A finger touch on the start screen switches to mobile mode and starts."""
    player = _make_player(config, is_mobile=False)
    lanes = create_lanes(1280, 500.0, config)
    state = _state("START")
    _post_and_handle(state, player, lanes, _finger_down())
    assert player.is_mobile
    assert state["phase"] == "PLAYING"


def test_starting_tap_does_not_also_jump(config):
    """The whole tap that starts the game (down, SDL's mouse copy, up) never jumps."""
    player = _make_player(config, is_mobile=True)
    lanes = create_lanes(1280, 500.0, config)
    state = _state("START")
    _post_and_handle(
        state,
        player,
        lanes,
        _finger_down(),
        _mouse_click(touch=True),
        _finger(pygame.FINGERUP),
    )
    assert state["phase"] == "PLAYING"
    assert not player.jump.is_jumping


def test_desktop_click_does_not_start_game(config):
    """On desktop the start screen still waits for SPACE."""
    player = _make_player(config, is_mobile=False)
    lanes = create_lanes(1280, 500.0, config)
    state = _state("START")
    _post_and_handle(state, player, lanes, _mouse_click())
    assert state["phase"] == "START"


def test_tap_restarts_after_game_over(config):
    """Tapping restarts after Game Over, but only once the fade has finished."""
    player = _make_player(config, is_mobile=True)
    lanes = create_lanes(1280, 500.0, config)
    state = _state("GAME_OVER")
    player.hud.lives = 0
    player.hud.trigger_game_over()

    _post_and_handle(state, player, lanes, _mouse_click())
    assert state["phase"] == "GAME_OVER"

    player.hud.game_over_timer = 0.0
    _post_and_handle(state, player, lanes, _mouse_click())
    assert state["phase"] == "PLAYING"
    assert player.lives == player.hud.max_lives
