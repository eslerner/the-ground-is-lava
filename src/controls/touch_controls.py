"""Touch controls for mobile: drag on the left half to move, touch the right to jump.

Jumping fires the moment a finger lands on the right half (not when it lifts),
so there is no tap-and-release delay before the player leaves the ground.
"""

from dataclasses import dataclass

import pygame

from config.data_structs import PointerEventPhase


@dataclass
class MobileTouchPointer:
    """A finger (or mouse button) currently held on the screen."""

    start_x: float
    x: float


class MobileTouchControls:
    """Turns touches into a movement direction (left-half drag) and jumps.

    Positions are normalized to 0..1 across the screen width, so the drag
    threshold and the jump zone are fractions of the screen and work at any
    resolution. A finger keeps the role of the half it first landed on, so a
    steering thumb that drifts right keeps steering instead of jumping.
    """

    def __init__(
        self,
        enabled: bool = False,
        drag_threshold: float = 0.03,
        jump_zone_start: float = 0.5,
    ):
        self.enabled = enabled
        self.drag_threshold = drag_threshold
        self.jump_zone_start = jump_zone_start
        self._pointers: dict[object, MobileTouchPointer] = {}
        self._drag_id: object | None = None

    def release_all_pointers(self) -> None:
        """Forget all held fingers."""
        self._pointers.clear()
        self._drag_id = None

    @property
    def steering_direction(self) -> int:
        """Return -1 (left), 1 (right), or 0 based on the steering finger."""
        pointer = self._pointers.get(self._drag_id)
        if pointer is None:
            return 0
        offset = pointer.x - pointer.start_x
        if abs(offset) < self.drag_threshold:
            return 0
        return 1 if offset > 0 else -1

    def is_in_jump_zone(self, x: float) -> bool:
        """Return True if a normalized x position is in the jump half."""
        return x >= self.jump_zone_start

    def handle_touch_event_and_detect_jump(self, event: pygame.event.Event) -> bool:
        """Track a touch event. Return True when a finger lands in the jump zone."""
        phase = self.classify_pointer_event(event.type)
        pointer_id, x = self._read_pointer_id_and_normalized_x(event, phase)
        if pointer_id is None:
            return False

        if phase == PointerEventPhase.PRESS:
            if self.is_in_jump_zone(x):
                # Jump now. The finger isn't tracked: it never steers, and its
                # motion/release are ignored like any unknown pointer.
                return True
            self._pointers[pointer_id] = MobileTouchPointer(start_x=x, x=x)
            return False

        pointer = self._pointers.get(pointer_id)
        if pointer is None:  # a jump finger, or the release of the start tap
            return False

        if phase == PointerEventPhase.MOTION:
            pointer.x = x
            dragged = abs(x - pointer.start_x) >= self.drag_threshold
            if dragged and self._drag_id is None:
                self._drag_id = pointer_id
            return False

        # Release
        del self._pointers[pointer_id]
        if pointer_id == self._drag_id:
            self._drag_id = None
        return False

    @staticmethod
    def classify_pointer_event(event_type: int) -> PointerEventPhase | None:
        """Classify a finger or mouse event; None for anything else."""
        match event_type:
            case pygame.FINGERDOWN | pygame.MOUSEBUTTONDOWN:
                return PointerEventPhase.PRESS
            case pygame.FINGERMOTION | pygame.MOUSEMOTION:
                return PointerEventPhase.MOTION
            case pygame.FINGERUP | pygame.MOUSEBUTTONUP:
                return PointerEventPhase.RELEASE
        return None

    @staticmethod
    def is_finger_event(event_type: int) -> bool:
        """Return True for finger events (as opposed to mouse events)."""
        return event_type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP)

    def _read_pointer_id_and_normalized_x(
        self, event: pygame.event.Event, phase: PointerEventPhase | None
    ) -> tuple[object, float]:
        """Return (pointer id, normalized x) for touch events, else (None, 0)."""
        if phase is not None:
            if self.is_finger_event(event.type):
                return ("finger", getattr(event, "finger_id", 0)), event.x

            # Mouse events only steer in mobile mode, and the copies SDL makes
            # of finger touches are skipped (the finger events handle those).
            if self.enabled and not getattr(event, "touch", False):
                surface = pygame.display.get_surface()
                width = surface.get_width() if surface else 1
                return "mouse", event.pos[0] / max(width, 1)
        return None, 0.0
