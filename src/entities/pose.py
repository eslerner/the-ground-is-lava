"""Where a runner is and how it looks: enough to draw it, or send it."""

from dataclasses import asdict, dataclass

import pygame


@dataclass(frozen=True)
class PlayerPose:
    """A runner's position and animation at one moment.

    x is the centre of the runner; z is how high it has jumped. visible is
    False on the "off" beats of the flashing after a hit.
    """

    x: float
    z: float = 0.0
    crouching: bool = False
    facing_right: bool = True
    frame: int = 0
    visible: bool = True

    def to_json_dict(self) -> dict:
        """The pose as a JSON-ready dict."""
        return asdict(self)

    def sprite_rect_on_ground(
        self, frame: pygame.Surface, ground_y: float
    ) -> pygame.Rect:
        """Where frame is drawn: feet on the ground line, raised by the jump."""
        return frame.get_rect(midbottom=(int(self.x), int(ground_y - self.z)))
