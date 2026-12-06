"""Module for managing the states of a player."""

import pygame

from entities.frame_timer import AnimationFrameTimer
from entities.sprites import PlayerSpriteFrames


class HurtFlashState:
    """Class to store information related to player hurt state + animation."""

    def __init__(self, duration: float = 1.2, flash_interval: float = 0.15):
        self.is_hurt = False
        self.seconds_left = 0.0
        self.duration = duration
        self.flash_interval = flash_interval
        self.flash_elapsed = 0.0
        self.flash_visible = True

    def start_hurt_flash(self):
        """Activate the hurt state and reset flash cycles."""
        self.is_hurt = True
        self.seconds_left = self.duration
        self.flash_visible = True
        self.flash_elapsed = 0.0

    def update(self, dt: float):
        """Update timers and toggle visibility for the flash effect."""
        if not self.is_hurt:
            return

        self.seconds_left -= dt
        self.flash_elapsed += dt
        if self.flash_elapsed >= self.flash_interval:
            self.flash_visible = not self.flash_visible
            self.flash_elapsed = 0.0

        if self.seconds_left <= 0:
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

    def start_jump(self):
        """Start a jump if not already airborne."""
        if not self.is_jumping:
            self.is_jumping = True
            self.vel = self.jump_power

    def land_on_ground(self):
        """Reset jump state back to the ground."""
        self.z = 0.0
        self.vel = 0.0
        self.is_jumping = False

    def advance_and_check_landed(self, dt: float) -> bool:
        """Advance jump physics. Returns True on the frame the player lands."""
        if not self.is_jumping:
            return False

        self.vel += self.gravity * dt
        self.z += self.vel * dt
        if self.z <= 0:
            self.land_on_ground()
            return True
        return False


class PlayerAnimationState:
    """Cycles through character walk and crouch frames based on movement state."""

    def __init__(
        self,
        target_size: tuple[int, int],
        crouch_height: int,
        frame_duration: float = 0.1,
    ):
        self.sprites = PlayerSpriteFrames.load_scaled_frames(target_size, crouch_height)
        self.frame_index = 0
        self.frame_timer = AnimationFrameTimer(frame_duration)
        self.facing_right = True
        self.is_crouching = False

    def update(self, dt: float, move_dir: int, is_crouching: bool = False):
        """Update crouch state, facing direction, and walk animation frame."""
        self.is_crouching = is_crouching

        if move_dir != 0:
            self.facing_right = move_dir > 0

        if move_dir == 0:
            self.frame_index = 0
            self.frame_timer.restart()
            return

        cycle = self.sprites.moving_frame_indices(is_crouching)
        if self.frame_index not in cycle:
            # Just started moving, or switched between walking and crouching.
            self.frame_index = cycle.start
            self.frame_timer.restart()

        if self.frame_timer.is_next_frame_due(dt):
            step = self.frame_index - cycle.start + 1
            self.frame_index = cycle.start + step % len(cycle)

    def get_current_frame(self) -> pygame.Surface:
        """Return the active surface based on crouch state, direction, and frame index."""
        return self.sprites.frame_for(
            crouching=self.is_crouching,
            facing_right=self.facing_right,
            index=self.frame_index,
        )
