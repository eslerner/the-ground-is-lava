"""Touch controls for mobile: drag on the left half to move; on the right half,
tap high to jump and hold low to crouch.

Jumping fires the moment a finger lands in the jump zone (not when it lifts),
so there is no tap-and-release delay before the player leaves the ground.
Crouching lasts for as long as a finger stays down in the crouch zone.
"""

from dataclasses import dataclass

import pygame

from config.configs import MobileTouchZonesConfig
from config.data_structs import MobileTouchZone, PointerEventPhase


@dataclass
class MobileTouchPointer:
    """A finger (or mouse button) currently held on the screen."""

    start_x: float
    x: float


class MobileTouchControls:
    """Turns touches into a movement direction, jumps, and a held crouch.

    Positions are normalized to 0..1 across the screen, so the drag threshold
    and the zones are fractions of the screen and work at any resolution. A
    finger keeps the role of the zone it first landed in, so a steering thumb
    that drifts right keeps steering, and a crouching thumb that slides up
    keeps crouching instead of jumping.
    """

    def __init__(
        self,
        enabled: bool = False,
        zones: MobileTouchZonesConfig | None = None,
    ):
        self.enabled = enabled
        self.zones = zones or MobileTouchZonesConfig()
        self._pointers: dict[object, MobileTouchPointer] = {}
        self._drag_id: object | None = None
        self._crouch_ids: set[object] = set()

    def release_all_pointers(self) -> None:
        """Forget all held fingers."""
        self._pointers.clear()
        self._drag_id = None
        self._crouch_ids.clear()

    @property
    def steering_direction(self) -> int:
        """Return -1 (left), 1 (right), or 0 based on the steering finger."""
        pointer = self._pointers.get(self._drag_id)
        if pointer is None:
            return 0
        offset = pointer.x - pointer.start_x
        if abs(offset) < self.zones.drag_threshold:
            return 0
        return 1 if offset > 0 else -1

    @property
    def is_crouch_held(self) -> bool:
        """True while a finger is held down in the crouch zone."""
        return bool(self._crouch_ids)

    def touch_zone_at(self, x: float, y: float) -> MobileTouchZone:
        """Return the zone a normalized (x, y) position falls in."""
        if x < self.zones.action_zone_start_x:
            return MobileTouchZone.MOVE
        if y >= self.zones.crouch_zone_start_y:
            return MobileTouchZone.CROUCH
        return MobileTouchZone.JUMP

    def handle_touch_event_and_detect_jump(self, event: pygame.event.Event) -> bool:
        """Track a touch event. Return True when a finger lands in the jump zone."""
        phase = self.classify_pointer_event(event.type)
        pointer_id, (x, y) = self._read_pointer_id_and_normalized_position(event, phase)
        if pointer_id is None:
            return False

        if phase == PointerEventPhase.PRESS:
            return self._assign_pressed_finger_and_detect_jump(pointer_id, x, y)

        if pointer_id in self._crouch_ids:
            if phase == PointerEventPhase.RELEASE:
                self._crouch_ids.discard(pointer_id)
            return False

        pointer = self._pointers.get(pointer_id)
        if pointer is None:  # a jump finger, or the release of the start tap
            return False

        if phase == PointerEventPhase.MOTION:
            pointer.x = x
            dragged = abs(x - pointer.start_x) >= self.zones.drag_threshold
            if dragged and self._drag_id is None:
                self._drag_id = pointer_id
            return False

        # Release
        del self._pointers[pointer_id]
        if pointer_id == self._drag_id:
            self._drag_id = None
        return False

    def _assign_pressed_finger_and_detect_jump(
        self, pointer_id: object, x: float, y: float
    ) -> bool:
        """Give a landing finger the role of its zone; True if that is jumping."""
        match self.touch_zone_at(x, y):
            case MobileTouchZone.JUMP:
                # Jump now. The finger isn't tracked: it never steers, and its
                # motion/release are ignored like any unknown pointer.
                return True
            case MobileTouchZone.CROUCH:
                self._crouch_ids.add(pointer_id)
            case MobileTouchZone.MOVE:
                self._pointers[pointer_id] = MobileTouchPointer(start_x=x, x=x)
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

    def _read_pointer_id_and_normalized_position(
        self, event: pygame.event.Event, phase: PointerEventPhase | None
    ) -> tuple[object, tuple[float, float]]:
        """Return (pointer id, normalized (x, y)) for touch events, else (None, ...)."""
        if phase is not None:
            if self.is_finger_event(event.type):
                finger_id = ("finger", getattr(event, "finger_id", 0))
                return finger_id, (event.x, event.y)

            # Mouse events only steer in mobile mode, and the copies SDL makes
            # of finger touches are skipped (the finger events handle those).
            if self.enabled and not getattr(event, "touch", False):
                surface = pygame.display.get_surface()
                width, height = surface.get_size() if surface else (1, 1)
                x, y = event.pos
                return "mouse", (x / max(width, 1), y / max(height, 1))
        return None, (0.0, 0.0)
