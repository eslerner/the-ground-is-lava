"""Unit tests for MobileTouchControls: drag left half to move, touch right half to jump."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
import pytest

from config.data_structs import PointerEventPhase
from controls.touch_controls import MobileTouchControls


def _finger(event_type: int, x: float, finger_id: int = 0) -> pygame.event.Event:
    return pygame.event.Event(event_type, x=x, y=0.5, finger_id=finger_id)


@pytest.fixture(name="controls")
def fixture_controls() -> MobileTouchControls:
    """Return mobile touch controls with a known drag threshold."""
    pygame.init()
    pygame.display.set_mode((1000, 500))
    return MobileTouchControls(enabled=True, drag_threshold=0.05)


def test_no_touch_means_no_movement(controls):
    """With nothing held, the player does not move."""
    assert controls.steering_direction == 0


def test_touch_on_right_half_jumps_immediately(controls):
    """A finger landing on the right half jumps on press, without waiting to lift."""
    assert controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.8))
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERUP, 0.8)
    )


def test_jump_zone_starts_at_the_middle(controls):
    """The jump zone is the right half of the screen."""
    assert controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.5, finger_id=1)
    )
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.49, finger_id=2)
    )


def test_touch_on_left_half_never_jumps(controls):
    """Pressing and releasing on the left half (the move zone) is not a jump."""
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.2)
    )
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERUP, 0.2)
    )


def test_jump_finger_does_not_steer(controls):
    """Sliding a jump finger around does not move the player."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.8))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.6))
    assert controls.steering_direction == 0


def test_small_wobble_does_not_steer(controls):
    """Moving less than the drag threshold does not steer."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.2))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.22))
    assert controls.steering_direction == 0


def test_drag_sets_direction(controls):
    """Dragging right/left of the start point steers right/left."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.25))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.35))
    assert controls.steering_direction == 1
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.15))
    assert controls.steering_direction == -1


def test_steering_finger_can_cross_into_right_half(controls):
    """A finger keeps the role of the half it landed on, so steering continues."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.4))
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERMOTION, 0.7)
    )
    assert controls.steering_direction == 1


def test_returning_to_start_stops(controls):
    """Dragging back to the start point stops; releasing then doesn't jump."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.2))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.4))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.2))
    assert controls.steering_direction == 0
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERUP, 0.2)
    )


def test_release_stops_movement(controls):
    """Lifting the steering finger stops movement."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.3))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.1))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERUP, 0.1))
    assert controls.steering_direction == 0


def test_second_finger_jump_does_not_change_steering(controls):
    """A second finger on the right jumps without changing the drag direction."""
    controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.3, finger_id=0)
    )
    controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERMOTION, 0.1, finger_id=0)
    )
    assert controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.9, finger_id=1)
    )
    controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERUP, 0.9, finger_id=1)
    )
    assert controls.steering_direction == -1


def test_unknown_release_is_ignored(controls):
    """A release for a finger we never saw go down (e.g. the start tap) is ignored."""
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERUP, 0.5)
    )
    assert controls.steering_direction == 0


def test_reset_forgets_held_fingers(controls):
    """reset() clears any held finger so the player stops moving."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.2))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.4))
    controls.release_all_pointers()
    assert controls.steering_direction == 0


def test_mouse_drag_uses_screen_width(controls):
    """Mouse positions are converted to a fraction of the screen width."""
    controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(200, 250))
    )
    controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEMOTION, pos=(300, 250))
    )
    assert controls.steering_direction == 1


def test_mouse_press_on_right_half_jumps(controls):
    """Browsers that send touches as mouse events still jump on press."""
    assert controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(800, 250))
    )


def test_mouse_copies_of_touches_are_ignored(controls):
    """SDL's mouse copy of a finger touch is skipped so it isn't counted twice."""
    assert not controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(800, 250), touch=True)
    )
    assert not controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(500, 250), touch=True)
    )


def test_mouse_ignored_when_not_mobile():
    """On desktop, mouse clicks and drags are not touch controls."""
    pygame.init()
    pygame.display.set_mode((1000, 500))
    controls = MobileTouchControls(enabled=False)
    assert not controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(800, 250))
    )
    controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEMOTION, pos=(900, 250))
    )
    assert controls.steering_direction == 0
    assert not controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(900, 250))
    )


def test_keyboard_events_are_ignored(controls):
    """Key presses are not touches."""
    assert not controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a)
    )
    assert controls.steering_direction == 0


@pytest.mark.parametrize(
    ("event_type", "phase"),
    [
        (pygame.FINGERDOWN, PointerEventPhase.PRESS),
        (pygame.MOUSEBUTTONDOWN, PointerEventPhase.PRESS),
        (pygame.FINGERMOTION, PointerEventPhase.MOTION),
        (pygame.MOUSEMOTION, PointerEventPhase.MOTION),
        (pygame.FINGERUP, PointerEventPhase.RELEASE),
        (pygame.MOUSEBUTTONUP, PointerEventPhase.RELEASE),
        (pygame.KEYDOWN, None),
        (pygame.QUIT, None),
    ],
)
def test_classify_pointer_event_by_phase(event_type, phase):
    """Finger and mouse events map to press/motion/release; others to None."""
    assert MobileTouchControls.classify_pointer_event(event_type) == phase


def test_only_finger_events_are_finger_events():
    """Mouse events are told apart from finger events."""
    assert MobileTouchControls.is_finger_event(pygame.FINGERDOWN)
    assert MobileTouchControls.is_finger_event(pygame.FINGERUP)
    assert not MobileTouchControls.is_finger_event(pygame.MOUSEBUTTONDOWN)
