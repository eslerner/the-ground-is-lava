"""Module for managing the states of a player."""

from pathlib import Path

import pygame


class HurtState:
    """Class to store information related to player hurt state + animation."""

    def __init__(self, duration: float = 1.2, flash_interval: float = 0.15):
        self.is_hurt = False
        self.timer = 0.0
        self.duration = duration
        self.flash_interval = flash_interval
        self.flash_elapsed = 0.0
        self.flash_visible = True

    def trigger(self):
        """Activate the hurt state and reset flash cycles."""
        self.is_hurt = True
        self.timer = self.duration
        self.flash_visible = True
        self.flash_elapsed = 0.0

    def update(self, dt: float):
        """Update timers and toggle visibility for the flash effect."""
        if not self.is_hurt:
            return

        self.timer -= dt
        self.flash_elapsed += dt
        if self.flash_elapsed >= self.flash_interval:
            self.flash_visible = not self.flash_visible
            self.flash_elapsed = 0.0

        if self.timer <= 0:
            self.is_hurt = False
            self.flash_visible = True


class JumpState:
    """Encapsulates vertical jump height, velocity, and physics."""

    def __init__(self, gravity: float, jump_power: float):
        self.gravity = gravity
        self.jump_power = jump_power
        self.z = 0.0
        self.vel = 0.0
        self.is_jumping = False

    def trigger(self):
        """Start a jump if not already airborne."""
        if not self.is_jumping:
            self.is_jumping = True
            self.vel = self.jump_power

    def reset(self):
        """Reset jump state back to the ground."""
        self.z = 0.0
        self.vel = 0.0
        self.is_jumping = False

    def update(self, dt: float) -> bool:
        """Advance jump physics. Returns True on the frame the player lands."""
        if not self.is_jumping:
            return False

        self.vel += self.gravity * dt
        self.z += self.vel * dt
        if self.z <= 0:
            self.reset()
            return True
        return False


class AnimationState:
    """Loads, flips, and cycles through character walk frames."""

    def __init__(self, target_size: tuple[int, int], frame_duration: float = 0.1):
        base_dir = Path(__file__).resolve().parent.parent
        img_dir = base_dir / "assets" / "images"

        self.right_frames: list[pygame.Surface] = []
        self.left_frames: list[pygame.Surface] = []

        for i in range(1, 9):
            raw_img = pygame.image.load(img_dir / f"w_r_{i}.png").convert_alpha()
            scaled = pygame.transform.smoothscale(raw_img, target_size)
            self.right_frames.append(scaled)
            self.left_frames.append(pygame.transform.flip(scaled, True, False))

        self.frame_index = 0
        self.timer = 0.0
        self.frame_duration = frame_duration
        self.facing_right = True

    def update(self, dt: float, move_dir: int):
        """Advance animation timer when moving, or reset to idle frame (0) when stopped."""
        if move_dir == 0:
            self.frame_index = 0
            self.timer = 0.0
            return

        self.facing_right = move_dir > 0
        self.timer += dt
        if self.timer >= self.frame_duration:
            self.timer -= self.frame_duration
            self.frame_index = (self.frame_index + 1) % len(self.right_frames)

    def get_current_frame(self) -> pygame.Surface:
        """Return the active surface based on direction and current frame index."""
        frames = self.right_frames if self.facing_right else self.left_frames
        return frames[self.frame_index]
