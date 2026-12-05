"""Touch controls for mobile: hold and drag to move, tap to jump."""

from dataclasses import dataclass

import pygame

PRESS_EVENTS = (pygame.FINGERDOWN, pygame.MOUSEBUTTONDOWN)
MOTION_EVENTS = (pygame.FINGERMOTION, pygame.MOUSEMOTION)
RELEASE_EVENTS = (pygame.FINGERUP, pygame.MOUSEBUTTONUP)
MOUSE_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION, pygame.MOUSEBUTTONUP)


@dataclass
class Pointer:
    """A finger (or mouse button) currently held on the screen."""

    start_x: float
    x: float
    dragged: bool = False


class TouchControls:
    """Turns touches into a movement direction (drag) and jumps (tap).

    Positions are normalized to 0..1 across the screen width, so the drag
    threshold is a fraction of the screen and works at any resolution.
    """

    def __init__(self, enabled: bool = False, drag_threshold: float = 0.03):
        self.enabled = enabled
        self.drag_threshold = drag_threshold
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

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Track a touch event. Return True when a tap (release without drag) ends."""
        pointer_id, x = self._read_pointer(event)
        if pointer_id is None:
            return False

        if event.type in PRESS_EVENTS:
            self._pointers[pointer_id] = Pointer(start_x=x, x=x)
            return False

        pointer = self._pointers.get(pointer_id)
        if pointer is None:  # e.g. the release of the tap that started the game
            return False

        if event.type in MOTION_EVENTS:
            pointer.x = x
            if abs(x - pointer.start_x) >= self.drag_threshold:
                pointer.dragged = True
                if self._drag_id is None:
                    self._drag_id = pointer_id
            return False

        # Release
        del self._pointers[pointer_id]
        if pointer_id == self._drag_id:
            self._drag_id = None
        return not pointer.dragged

    def _read_pointer(self, event: pygame.event.Event) -> tuple[object, float]:
        """Return (pointer id, normalized x) for touch events, else (None, 0)."""
        if event.type in PRESS_EVENTS + MOTION_EVENTS + RELEASE_EVENTS:
            if event.type not in MOUSE_EVENTS:
                return ("finger", getattr(event, "finger_id", 0)), event.x

            # Mouse events only steer in mobile mode, and the copies SDL makes
            # of finger touches are skipped (the finger events handle those).
            if self.enabled and not getattr(event, "touch", False):
                surface = pygame.display.get_surface()
                width = surface.get_width() if surface else 1
                return "mouse", event.pos[0] / max(width, 1)
        return None, 0.0
