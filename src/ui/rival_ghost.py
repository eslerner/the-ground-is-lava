"""The other player's runner, drawn see-through in your arena."""

from dataclasses import replace

import pygame

from config.configs import GhostConfig
from entities.pose import PlayerPose
from entities.sprites import PlayerSprites, tint_surface


class RivalGhost:
    """Draws the rival's runner as a tinted, see-through ghost.

    Poses arrive a few times a second; follow() glides the ghost towards each
    new one so it moves smoothly in between.
    """

    def __init__(self, config: GhostConfig | None = None) -> None:
        self.config = config or GhostConfig()
        self.shown: PlayerPose | None = None
        self._frames: dict[tuple[bool, bool, int], pygame.Surface] = {}

    def follow(self, target: PlayerPose | None, dt: float) -> None:
        """Move towards the latest pose; None (no rival running) hides the ghost."""
        if target is None or self.shown is None:
            self.shown = target
            return
        step = min(1.0, self.config.follow_rate * dt)
        self.shown = replace(
            target,
            x=self.shown.x + (target.x - self.shown.x) * step,
            z=self.shown.z + (target.z - self.shown.z) * step,
        )

    def draw(
        self, screen: pygame.Surface, sprites: PlayerSprites, ground_y: float
    ) -> None:
        """Draw the ghost (if any) standing on the same ground line as you."""
        pose = self.shown
        if pose is None or not pose.visible:
            return
        frame = self._frame(sprites, pose)
        screen.blit(frame, pose.rect(frame, ground_y))

    def _frame(self, sprites: PlayerSprites, pose: PlayerPose) -> pygame.Surface:
        """The tinted, see-through frame for a pose (each one made only once)."""
        key = (pose.crouching, pose.facing_right, pose.frame)
        if key not in self._frames:
            frame = tint_surface(
                sprites.frame(
                    crouching=pose.crouching,
                    facing_right=pose.facing_right,
                    index=pose.frame,
                ),
                self.config.tint,
            )
            frame.set_alpha(self.config.alpha)
            self._frames[key] = frame
        return self._frames[key]
