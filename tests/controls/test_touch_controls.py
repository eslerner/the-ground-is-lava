"""Unit tests for MobileTouchControls: drag left to move, tap right to jump, hold to crouch."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
import pytest

from config.configs import MobileTouchZonesConfig
from config.data_structs import MobileTouchZone, PointerEventPhase
from controls.touch_controls import MobileTouchControls


def _finger(
    event_type: int, x: float, finger_id: int = 0, y: float = 0.5
) -> pygame.event.Event:
    return pygame.event.Event(event_type, x=x, y=y, finger_id=finger_id)


@pytest.fixture(name="controls")
def fixture_controls() -> MobileTouchControls:
    """Return mobile touch controls with a known drag threshold."""
    pygame.init()
    pygame.display.set_mode((1000, 500))
    return MobileTouchControls(
        enabled=True, zones=MobileTouchZonesConfig(drag_threshold=0.05)
    )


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
    """The jump zone starts halfway across the screen."""
    assert controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.5, finger_id=1)
    )
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.49, finger_id=2)
    )


@pytest.mark.parametrize(
    ("x", "y", "zone"),
    [
        (0.2, 0.1, MobileTouchZone.MOVE),
        (0.2, 0.9, MobileTouchZone.MOVE),
        (0.5, 0.0, MobileTouchZone.JUMP),
        (0.9, 0.625, MobileTouchZone.JUMP),
        (0.9, 0.65, MobileTouchZone.CROUCH),
        (0.5, 1.0, MobileTouchZone.CROUCH),
    ],
)
def test_touch_zone_at_splits_the_right_half_by_height(controls, x, y, zone):
    """Left half moves; on the right, high up jumps and low down crouches."""
    assert controls.touch_zone_at(x, y) == zone


def test_crouch_zone_is_configurable():
    """crouch_zone_start_y moves the line between jumping and crouching."""
    controls = MobileTouchControls(
        enabled=True, zones=MobileTouchZonesConfig(crouch_zone_start_y=0.25)
    )
    assert controls.touch_zone_at(0.9, 0.125) == MobileTouchZone.JUMP
    assert controls.touch_zone_at(0.9, 0.25) == MobileTouchZone.CROUCH


def test_crouch_lasts_while_the_finger_is_held(controls):
    """A finger held low on the right crouches without jumping, until it lifts."""
    assert not controls.is_crouch_held
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.9, y=0.9)
    )
    assert controls.is_crouch_held
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERUP, 0.9, y=0.9))
    assert not controls.is_crouch_held


def test_crouch_finger_sliding_up_keeps_crouching(controls):
    """A crouch finger keeps its role when it drifts into the jump zone."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.9, y=0.9))
    assert not controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERMOTION, 0.6, y=0.2)
    )
    assert controls.is_crouch_held
    assert controls.steering_direction == 0


def test_steer_and_crouch_together(controls):
    """One thumb steers while the other holds crouch."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.3))
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERMOTION, 0.4))
    controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERDOWN, 0.9, finger_id=1, y=0.9)
    )
    assert controls.is_crouch_held
    assert controls.steering_direction == 1
    controls.handle_touch_event_and_detect_jump(
        _finger(pygame.FINGERUP, 0.9, finger_id=1, y=0.9)
    )
    assert not controls.is_crouch_held
    assert controls.steering_direction == 1


def test_release_all_pointers_lets_go_of_crouch(controls):
    """Starting over forgets a held crouch finger."""
    controls.handle_touch_event_and_detect_jump(_finger(pygame.FINGERDOWN, 0.9, y=0.9))
    controls.release_all_pointers()
    assert not controls.is_crouch_held


def test_mouse_held_low_on_the_right_crouches(controls):
    """Browsers that send touches as mouse events can still crouch."""
    assert not controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(900, 450))
    )
    assert controls.is_crouch_held
    controls.handle_touch_event_and_detect_jump(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(900, 450))
    )
    assert not controls.is_crouch_held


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
