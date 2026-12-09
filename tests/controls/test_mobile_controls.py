"""Unit tests for mobile controls: tap a difficulty, touch-zone move/jump/crouch."""

import os
from collections import defaultdict

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
import pytest

from config.data_structs import Difficulty, GameStateKey, MobileTouchZone
from controls.event_handler import process_pygame_events
from entities.lava import GroundLavaLane, create_ground_lava_lanes
from entities.player import Player
from ui.difficulty_menu import DifficultyMenu
from ui.start_screen import StartScreen


def _held_keys(*held: int) -> defaultdict:
    """Stand-in for pygame.key.get_pressed() with a chosen set of held keys."""
    return defaultdict(bool, {key: True for key in held})


def _finger(event_type: int, x: float = 0.5, finger_id: int = 0, y: float = 0.5):
    return pygame.event.Event(event_type, x=x, y=y, finger_id=finger_id)


def _finger_down(
    x: float = 0.8, finger_id: int = 0, y: float = 0.5
) -> pygame.event.Event:
    return _finger(pygame.FINGERDOWN, x, finger_id, y)


def _mouse_click(*, touch: bool = False, x: int = 1000) -> pygame.event.Event:
    return pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, button=1, pos=(x, 10), touch=touch
    )


def _make_player(config: dict, *, is_mobile: bool) -> Player:
    return Player(640.0, 500.0, config, is_mobile=is_mobile)


def _post_and_handle(
    state: dict, player: Player, lanes: list[GroundLavaLane], *events
) -> None:
    pygame.event.clear()
    for event in events:
        pygame.event.post(event)
    process_pygame_events(state, player, lanes, StartScreen())


def _button_center(difficulty: Difficulty) -> tuple[int, int]:
    """Screen centre of a difficulty button on the 1280x720 test display."""
    menu = DifficultyMenu()
    index = menu.options.index(difficulty)
    return menu.buttons.button_rects(pygame.display.get_surface().get_width())[
        index
    ].center


def _tap_button(difficulty: Difficulty, finger_id: int = 0) -> pygame.event.Event:
    """A finger landing on a difficulty button (finger coords are 0..1)."""
    x, y = _button_center(difficulty)
    width, height = pygame.display.get_surface().get_size()
    return pygame.event.Event(
        pygame.FINGERDOWN, x=x / width, y=y / height, finger_id=finger_id
    )


def _click_button(difficulty: Difficulty, *, touch: bool = False):
    """A mouse click on a difficulty button."""
    return pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, button=1, pos=_button_center(difficulty), touch=touch
    )


def _state(phase: str) -> dict:
    return {GameStateKey.RUNNING: True, GameStateKey.DT: 0.0, "phase": phase}


def test_mobile_touch_on_right_jumps_on_press(config):
    """On mobile, a finger landing on the right half jumps right away."""
    player = _make_player(config, is_mobile=True)
    player.handle_gameplay_input(_finger_down(0.8))
    assert player.jump_state.is_jumping, "No waiting for the finger to lift"


def test_mobile_touch_on_left_does_not_jump(config):
    """The left half is for moving, so touching it never jumps."""
    player = _make_player(config, is_mobile=True)
    player.handle_gameplay_input(_finger_down(0.2))
    player.handle_gameplay_input(_finger(pygame.FINGERUP, 0.2))
    assert not player.jump_state.is_jumping


def test_mobile_mouse_press_makes_player_jump(config):
    """If the browser only sends mouse events for touches, a press still jumps."""
    player = _make_player(config, is_mobile=True)
    player.handle_gameplay_input(_mouse_click(x=1000))
    assert player.jump_state.is_jumping


def test_drag_right_moves_player_right(config, monkeypatch):
    """Holding and dragging right moves the player right, without jumping."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    start_x = player.pos.x
    player.handle_gameplay_input(_finger_down(0.2))
    player.handle_gameplay_input(_finger(pygame.FINGERMOTION, 0.3))
    player.update(0.1)
    assert player.pos.x > start_x

    player.handle_gameplay_input(_finger(pygame.FINGERUP, 0.3))
    assert not player.jump_state.is_jumping, "Dragging never jumps"
    moved_x = player.pos.x
    player.update(0.1)
    assert player.pos.x == moved_x, "Player stops when the finger lifts"


def test_drag_left_moves_player_left(config, monkeypatch):
    """Holding and dragging left moves the player left."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    start_x = player.pos.x
    player.handle_gameplay_input(_finger_down(0.3))
    player.handle_gameplay_input(_finger(pygame.FINGERMOTION, 0.2))
    player.update(0.1)
    assert player.pos.x < start_x


def test_mouse_drag_moves_player_on_mobile(config, monkeypatch):
    """Browsers that report touches as mouse events can still drag to move."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    start_x = player.pos.x
    player.handle_gameplay_input(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(400, 360))
    )
    player.handle_gameplay_input(
        pygame.event.Event(pygame.MOUSEMOTION, pos=(200, 360), buttons=(1, 0, 0))
    )
    player.update(0.1)
    assert player.pos.x < start_x


def test_desktop_mouse_drag_does_not_move(config, monkeypatch):
    """On desktop, dragging the mouse does not move the player."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=False)
    start_x = player.pos.x
    player.handle_gameplay_input(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(640, 360))
    )
    player.handle_gameplay_input(
        pygame.event.Event(pygame.MOUSEMOTION, pos=(1000, 360), buttons=(1, 0, 0))
    )
    player.update(0.1)
    assert player.pos.x == start_x


def test_second_finger_jumps_while_dragging(config, monkeypatch):
    """One thumb steers on the left while the other jumps on the right."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    start_x = player.pos.x
    player.handle_gameplay_input(_finger_down(0.2, finger_id=0))
    player.handle_gameplay_input(_finger(pygame.FINGERMOTION, 0.3, finger_id=0))
    player.handle_gameplay_input(_finger_down(0.8, finger_id=1))
    assert player.jump_state.is_jumping
    player.update(0.1)
    assert player.pos.x > start_x


def test_finger_lifted_while_hurt_stops_movement(config, monkeypatch):
    """Lifting a finger during the hurt flash doesn't leave the player moving."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    player.handle_gameplay_input(_finger_down(0.2))
    player.handle_gameplay_input(_finger(pygame.FINGERMOTION, 0.4))
    player.lose_life_and_respawn()
    player.handle_gameplay_input(_finger(pygame.FINGERUP, 0.4))
    player.hurt_state.is_hurt = False

    start_x = player.pos.x
    player.update(0.1)
    assert player.pos.x == start_x


def test_finger_touch_switches_desktop_player_to_mobile(config):
    """If detection missed a phone, the first touch switches to mobile and jumps."""
    player = _make_player(config, is_mobile=False)
    player.handle_gameplay_input(_finger_down(0.8))
    assert player.is_mobile
    assert player.hud.is_mobile
    assert player.jump_state.is_jumping


def test_desktop_mouse_click_does_not_jump(config):
    """On desktop, clicking the mouse does not jump (W does)."""
    player = _make_player(config, is_mobile=False)
    player.handle_gameplay_input(_mouse_click())
    assert not player.jump_state.is_jumping
    player.handle_gameplay_input(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w))
    assert player.jump_state.is_jumping


def test_mobile_player_crouches_while_crouch_touch_is_held(config, monkeypatch):
    """A finger held low on the right crouches; lifting it stands back up."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    player.handle_gameplay_input(_finger_down(0.9, y=0.9))
    player.update(1 / 60)
    assert player.is_crouching
    assert not player.jump_state.is_jumping, "Crouching never jumps"

    player.handle_gameplay_input(_finger(pygame.FINGERUP, 0.9, y=0.9))
    player.update(1 / 60)
    assert not player.is_crouching


def test_mobile_player_can_crouch_walk(config, monkeypatch):
    """Steering with one thumb while holding crouch moves at crouch speed."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    speed = player.config.speed * player.config.crouch_speed_ratio
    player.handle_gameplay_input(_finger_down(0.2, finger_id=0))
    player.handle_gameplay_input(_finger(pygame.FINGERMOTION, 0.3, finger_id=0))
    player.handle_gameplay_input(_finger_down(0.9, finger_id=1, y=0.9))
    start_x = player.pos.x
    player.update(0.125)
    assert player.is_crouching
    assert player.pos.x == pytest.approx(start_x + speed * 0.125)


def test_mobile_player_cannot_crouch_mid_jump(config, monkeypatch):
    """Holding crouch in the air does nothing until the player lands."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    player.handle_gameplay_input(_finger_down(0.9, finger_id=0, y=0.2))
    player.handle_gameplay_input(_finger_down(0.9, finger_id=1, y=0.9))
    player.update(1 / 60)
    assert player.jump_state.is_jumping
    assert not player.is_crouching


def test_crouch_touch_while_hurt_still_lets_go(config, monkeypatch):
    """Lifting the crouch finger during the hurt flash doesn't leave it held."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player = _make_player(config, is_mobile=True)
    player.handle_gameplay_input(_finger_down(0.9, y=0.9))
    player.lose_life_and_respawn()
    player.handle_gameplay_input(_finger(pygame.FINGERUP, 0.9, y=0.9))
    player.hurt_state.is_hurt = False
    player.update(1 / 60)
    assert not player.is_crouching


def test_desktop_player_can_still_crouch(config, monkeypatch):
    """Holding S still crouches on desktop."""
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: _held_keys(pygame.K_s))
    player = _make_player(config, is_mobile=False)
    player.update(1 / 60)
    assert player.animation.is_crouching


def test_crouching_player_can_move_slower(config, monkeypatch):
    """Holding S with A or D crouch-walks, at crouch_speed_ratio of full speed."""
    player = _make_player(config, is_mobile=False)
    speed = player.config.speed * player.config.crouch_speed_ratio

    monkeypatch.setattr(
        pygame.key, "get_pressed", lambda: _held_keys(pygame.K_s, pygame.K_d)
    )
    start_x = player.pos.x
    player.update(0.1)
    assert player.is_crouching
    assert player.pos.x == pytest.approx(start_x + speed * 0.1)
    assert player.animation.facing_right

    monkeypatch.setattr(
        pygame.key, "get_pressed", lambda: _held_keys(pygame.K_s, pygame.K_a)
    )
    start_x = player.pos.x
    player.update(0.1)
    assert player.is_crouching
    assert player.pos.x == pytest.approx(start_x - speed * 0.1)
    assert not player.animation.facing_right


def test_tap_on_difficulty_starts_game_on_mobile(config):
    """Tapping a difficulty button on the start screen begins the game."""
    player = _make_player(config, is_mobile=True)
    lanes = create_ground_lava_lanes(1280, 500.0, config)
    state = _state("START")
    _post_and_handle(state, player, lanes, _click_button(Difficulty.EASY))
    assert state["phase"] == "PLAYING"
    assert all(lane.config.max_per_side == 1 for lane in lanes), "EASY settings"


def test_first_touch_on_difficulty_enables_mobile_and_starts(config):
    """A finger on a difficulty button switches to mobile mode and starts."""
    player = _make_player(config, is_mobile=False)
    lanes = create_ground_lava_lanes(1280, 500.0, config)
    state = _state("START")
    _post_and_handle(state, player, lanes, _tap_button(Difficulty.MID))
    assert player.is_mobile
    assert state["phase"] == "PLAYING"


def test_tap_outside_buttons_does_not_start(config):
    """Tapping empty space on the start screen does nothing."""
    player = _make_player(config, is_mobile=True)
    lanes = create_ground_lava_lanes(1280, 500.0, config)
    state = _state("START")
    _post_and_handle(state, player, lanes, _finger_down(0.5))
    assert state["phase"] == "START"
    assert player.is_mobile, "Any touch still switches on mobile mode"


def test_starting_tap_does_not_also_jump(config):
    """The whole tap that picks HARD (on the jump half) never makes the player jump."""
    player = _make_player(config, is_mobile=True)
    lanes = create_ground_lava_lanes(1280, 500.0, config)
    state = _state("START")
    hard_x = _button_center(Difficulty.HARD)[0] / 1280
    assert hard_x > 0.5, "HARD sits on the jump half, so this tests the hand-off"
    _post_and_handle(
        state,
        player,
        lanes,
        _tap_button(Difficulty.HARD),
        _click_button(Difficulty.HARD, touch=True),
        _finger(pygame.FINGERUP, hard_x),
    )
    assert state["phase"] == "PLAYING"
    assert not player.jump_state.is_jumping


def test_desktop_click_on_difficulty_starts_game(config):
    """On desktop, clicking a difficulty button also starts the game."""
    player = _make_player(config, is_mobile=False)
    lanes = create_ground_lava_lanes(1280, 500.0, config)
    state = _state("START")
    _post_and_handle(state, player, lanes, _mouse_click(x=10))
    assert state["phase"] == "START", "A click away from the buttons does nothing"
    _post_and_handle(state, player, lanes, _click_button(Difficulty.HARD))
    assert state["phase"] == "PLAYING"
    assert not player.is_mobile


def test_tap_restarts_after_game_over(config):
    """Picking a difficulty restarts after Game Over, but only once the fade ends."""
    player = _make_player(config, is_mobile=True)
    lanes = create_ground_lava_lanes(1280, 500.0, config)
    state = _state("GAME_OVER")
    player.hud.lives = 0
    player.hud.start_game_over_fade()

    _post_and_handle(state, player, lanes, _tap_button(Difficulty.MID))
    assert state["phase"] == "GAME_OVER"

    player.hud.game_over_timer = 0.0
    _post_and_handle(state, player, lanes, _tap_button(Difficulty.MID))
    assert state["phase"] == "PLAYING"
    assert player.lives == player.hud.max_lives


def test_jump_touch_while_hurt_is_ignored(config):
    """Touching the jump zone during the hurt flash does nothing."""
    player = _make_player(config, is_mobile=True)
    player.lose_life_and_respawn()
    player.handle_gameplay_input(_finger_down(0.8))
    assert not player.jump_state.is_jumping


def test_mobile_play_screen_shows_touch_guides(config):
    """On mobile the crouch and jump button outlines are drawn over the play screen."""
    player = _make_player(config, is_mobile=True)
    screen = pygame.display.get_surface()

    screen.fill((0, 0, 0))
    player.hud.draw_touch_guides_or_game_over_title(screen, "PLAYING")
    hints = player.hud.touch_hints.config
    zones = player.touch_controls.zones
    inset = hints.action_button_radius + hints.margin
    ring_x = screen.get_width() - hints.margin - 2  # right edge of each ring
    crouch_y = screen.get_height() - inset
    jump_y = round(screen.get_height() * zones.crouch_zone_start_y) - inset
    assert screen.get_at((ring_x, crouch_y)) != (0, 0, 0, 255), "Crouch button"
    assert screen.get_at((ring_x, jump_y)) != (0, 0, 0, 255), "Jump button"
    width, height = screen.get_size()
    assert player.touch_controls.touch_zone_at(ring_x / width, crouch_y / height) == (
        MobileTouchZone.CROUCH
    )
    assert player.touch_controls.touch_zone_at(ring_x / width, jump_y / height) == (
        MobileTouchZone.JUMP
    )

    overlay = player.hud.touch_hints.cached_overlay_for_size(screen.get_size())
    assert (
        player.hud.touch_hints.cached_overlay_for_size(screen.get_size()) is overlay
    ), "Cached"


def test_desktop_play_screen_has_no_touch_guides(config):
    """Desktop players don't see the touch-zone guides."""
    player = _make_player(config, is_mobile=False)
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    player.hud.draw_touch_guides_or_game_over_title(screen, "PLAYING")
    assert (
        pygame.mask.from_threshold(screen, (0, 0, 0), (1, 1, 1, 255)).count()
        == screen.get_width() * screen.get_height()
    )
