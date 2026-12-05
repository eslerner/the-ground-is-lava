"""Touch controls for mobile: drag on the left half to move, touch the right to jump.

Jumping fires the moment a finger lands on the right half (not when it lifts),
so there is no tap-and-release delay before the player leaves the ground.
"""

from dataclasses import dataclass

import pygame


@dataclass
class Pointer:
    """A finger (or mouse button) currently held on the screen."""

    start_x: float
    x: float


class TouchControls:
    """Turns touches into a movement direction (left-half drag) and jumps.

    Positions are normalized to 0..1 across the screen width, so the drag
    threshold and the jump zone are fractions of the screen and work at any
    resolution. A finger keeps the role of the half it first landed on, so a
    steering thumb that drifts right keeps steering instead of jumping.
    """

    PRESS_EVENTS = (pygame.FINGERDOWN, pygame.MOUSEBUTTONDOWN)
    MOTION_EVENTS = (pygame.FINGERMOTION, pygame.MOUSEMOTION)
    RELEASE_EVENTS = (pygame.FINGERUP, pygame.MOUSEBUTTONUP)
    MOUSE_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION, pygame.MOUSEBUTTONUP)

    def __init__(
        self,
        enabled: bool = False,
        drag_threshold: float = 0.03,
        jump_zone_start: float = 0.5,
    ):
        self.enabled = enabled
        self.drag_threshold = drag_threshold
        self.jump_zone_start = jump_zone_start
        self._pointers: dict[object, Pointer] = {}
        self._drag_id: object | None = None

    def reset(self) -> None:
        """Forget all held fingers."""
        self._pointers.clear()
        self._drag_id = None

    @property
    def move_dir(self) -> int:
        """Return -1 (left), 1 (right), or 0 based on the steering finger."""
        pointer = self._pointers.get(self._drag_id)
        if pointer is None:
            return 0
        offset = pointer.x - pointer.start_x
        if abs(offset) < self.drag_threshold:
            return 0
        return 1 if offset > 0 else -1

    def is_jump_zone(self, x: float) -> bool:
        """Return True if a normalized x position is in the jump half."""
        return x >= self.jump_zone_start

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Track a touch event. Return True when a finger lands in the jump zone."""
        pointer_id, x = self._read_pointer(event)
        if pointer_id is None:
            return False

        if event.type in self.PRESS_EVENTS:
            if self.is_jump_zone(x):
                # Jump now. The finger isn't tracked: it never steers, and its
                # motion/release are ignored like any unknown pointer.
                return True
            self._pointers[pointer_id] = Pointer(start_x=x, x=x)
            return False

        pointer = self._pointers.get(pointer_id)
        if pointer is None:  # a jump finger, or the release of the start tap
            return False

        if event.type in self.MOTION_EVENTS:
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

    def _read_pointer(self, event: pygame.event.Event) -> tuple[object, float]:
        """Return (pointer id, normalized x) for touch events, else (None, 0)."""
        if event.type in self.PRESS_EVENTS + self.MOTION_EVENTS + self.RELEASE_EVENTS:
            if event.type not in self.MOUSE_EVENTS:
                return ("finger", getattr(event, "finger_id", 0)), event.x

            # Mouse events only steer in mobile mode, and the copies SDL makes
            # of finger touches are skipped (the finger events handle those).
            if self.enabled and not getattr(event, "touch", False):
                surface = pygame.display.get_surface()
                width = surface.get_width() if surface else 1
                return "mouse", event.pos[0] / max(width, 1)
        return None, 0.0
