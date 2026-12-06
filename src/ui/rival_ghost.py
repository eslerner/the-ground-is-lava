"""The other player's runner, drawn see-through in your arena."""

from dataclasses import replace

import pygame

from config.configs import RivalGhostConfig
from entities.pose import PlayerPose
from entities.sprites import PlayerSpriteFrames, tint_sprite_keeping_shading


class RivalGhost:
    """Draws the rival's runner as a tinted, see-through ghost.

    Poses arrive a few times a second; follow() glides the ghost towards each
    new one so it moves smoothly in between.
    """

    def __init__(self, config: RivalGhostConfig | None = None) -> None:
        self.config = config or RivalGhostConfig()
        self.displayed_pose: PlayerPose | None = None
        self._frames: dict[tuple[bool, bool, int], pygame.Surface] = {}

    def glide_toward_pose(self, target: PlayerPose | None, dt: float) -> None:
        """Move towards the latest pose; None (no rival running) hides the ghost."""
        if target is None or self.displayed_pose is None:
            self.displayed_pose = target
            return
        step = min(1.0, self.config.follow_rate * dt)
        self.displayed_pose = replace(
            target,
            x=self.displayed_pose.x + (target.x - self.displayed_pose.x) * step,
            z=self.displayed_pose.z + (target.z - self.displayed_pose.z) * step,
        )

    def draw(
        self, screen: pygame.Surface, sprites: PlayerSpriteFrames, ground_y: float
    ) -> None:
        """Draw the ghost (if any) standing on the same ground line as you."""
        pose = self.displayed_pose
        if pose is None or not pose.visible:
            return
        frame = self._ghost_frame_for_pose(sprites, pose)
        screen.blit(frame, pose.sprite_rect_on_ground(frame, ground_y))

    def _ghost_frame_for_pose(
        self, sprites: PlayerSpriteFrames, pose: PlayerPose
    ) -> pygame.Surface:
        """The tinted, see-through frame for a pose (each one made only once)."""
        key = (pose.crouching, pose.facing_right, pose.frame)
        if key not in self._frames:
            frame = tint_sprite_keeping_shading(
                sprites.frame_for(
                    crouching=pose.crouching,
                    facing_right=pose.facing_right,
                    index=pose.frame,
                ),
                self.config.tint,
            )
            frame.set_alpha(self.config.alpha)
            self._frames[key] = frame
        return self._frames[key]
