"""Unit tests for TouchControls: drag to move, tap to jump."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
import pytest

from touch_controls import TouchControls


def _finger(event_type: int, x: float, finger_id: int = 0) -> pygame.event.Event:
    return pygame.event.Event(event_type, x=x, y=0.5, finger_id=finger_id)


@pytest.fixture(name="controls")
def fixture_controls() -> TouchControls:
    """Return mobile touch controls with a known drag threshold."""
    pygame.init()
    pygame.display.set_mode((1000, 500))
    return TouchControls(enabled=True, drag_threshold=0.05)


def test_no_touch_means_no_movement(controls):
    """With nothing held, the player does not move."""
    assert controls.move_dir == 0


def test_tap_is_reported_on_release(controls):
    """Press and release without dragging is a tap."""
    assert not controls.handle_event(_finger(pygame.FINGERDOWN, 0.5))
    assert controls.handle_event(_finger(pygame.FINGERUP, 0.5))


def test_small_wobble_is_still_a_tap(controls):
    """Moving less than the drag threshold neither steers nor cancels the tap."""
    controls.handle_event(_finger(pygame.FINGERDOWN, 0.5))
    controls.handle_event(_finger(pygame.FINGERMOTION, 0.52))
    assert controls.move_dir == 0
    assert controls.handle_event(_finger(pygame.FINGERUP, 0.52))


def test_drag_sets_direction(controls):
    """Dragging right/left of the start point steers right/left."""
    controls.handle_event(_finger(pygame.FINGERDOWN, 0.5))
    controls.handle_event(_finger(pygame.FINGERMOTION, 0.6))
    assert controls.move_dir == 1
    controls.handle_event(_finger(pygame.FINGERMOTION, 0.4))
    assert controls.move_dir == -1


def test_returning_to_start_stops_but_is_not_a_tap(controls):
    """Dragging back to the start point stops; releasing then doesn't jump."""
    controls.handle_event(_finger(pygame.FINGERDOWN, 0.5))
    controls.handle_event(_finger(pygame.FINGERMOTION, 0.7))
    controls.handle_event(_finger(pygame.FINGERMOTION, 0.5))
    assert controls.move_dir == 0
    assert not controls.handle_event(_finger(pygame.FINGERUP, 0.5))


def test_release_stops_movement(controls):
    """Lifting the steering finger stops movement."""
    controls.handle_event(_finger(pygame.FINGERDOWN, 0.5))
    controls.handle_event(_finger(pygame.FINGERMOTION, 0.3))
    controls.handle_event(_finger(pygame.FINGERUP, 0.3))
    assert controls.move_dir == 0


def test_second_finger_tap_does_not_change_steering(controls):
    """A tap with another finger jumps without changing the drag direction."""
    controls.handle_event(_finger(pygame.FINGERDOWN, 0.5, finger_id=0))
    controls.handle_event(_finger(pygame.FINGERMOTION, 0.3, finger_id=0))
    controls.handle_event(_finger(pygame.FINGERDOWN, 0.9, finger_id=1))
    assert controls.handle_event(_finger(pygame.FINGERUP, 0.9, finger_id=1))
    assert controls.move_dir == -1


def test_unknown_release_is_ignored(controls):
    """A release for a finger we never saw go down (e.g. the start tap) is ignored."""
    assert not controls.handle_event(_finger(pygame.FINGERUP, 0.5))
    assert controls.move_dir == 0


def test_reset_forgets_held_fingers(controls):
    """reset() clears any held finger so the player stops moving."""
    controls.handle_event(_finger(pygame.FINGERDOWN, 0.5))
    controls.handle_event(_finger(pygame.FINGERMOTION, 0.8))
    controls.reset()
    assert controls.move_dir == 0


def test_mouse_drag_uses_screen_width(controls):
    """Mouse positions are converted to a fraction of the screen width."""
    controls.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(500, 250))
    )
    controls.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(600, 250)))
    assert controls.move_dir == 1


def test_mouse_copies_of_touches_are_ignored(controls):
    """SDL's mouse copy of a finger touch is skipped so it isn't counted twice."""
    controls.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(500, 250), touch=True)
    )
    assert not controls.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(500, 250), touch=True)
    )


def test_mouse_ignored_when_not_mobile():
    """On desktop, mouse clicks and drags are not touch controls."""
    pygame.init()
    pygame.display.set_mode((1000, 500))
    controls = TouchControls(enabled=False)
    controls.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(500, 250))
    )
    controls.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(900, 250)))
    assert controls.move_dir == 0
    assert not controls.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(900, 250))
    )


def test_keyboard_events_are_ignored(controls):
    """Key presses are not touches."""
    assert not controls.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a))
    assert controls.move_dir == 0
