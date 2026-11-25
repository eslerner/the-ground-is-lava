"""Module for managing the states of a player."""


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
