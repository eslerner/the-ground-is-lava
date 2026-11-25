"""Module for the Player character class."""

import pygame

from configs import PlayerConfig
from data_structs import Colors
from hud import HeadsUpDisplay
from states import HurtState, JumpState


class Player:
    """Class to instantiate a player in the game."""

    def __init__(self, x: float, y: float, config: dict):
        self.config = PlayerConfig.from_dict(config, x, y)
        self.pos = self.config.spawn_pos.copy()

        # Sub-states & UI
        self.jump = JumpState(self.config.gravity, self.config.jump_power)
        self.hurt_state = HurtState()
        self.hud = HeadsUpDisplay()

    def take_hit(self):
        """Trigger hurt state, lose a life, and reset position."""
        if self.hurt_state.is_hurt:
            return

        self.hud.lose_life()
        self.hurt_state.trigger()

        # Reset position and jump state
        self.pos.update(self.config.spawn_pos)
        self.jump.reset()

    def handle_event(self, event):
        """Handle individual Pygame events (like jump triggers)."""
        if self.hurt_state.is_hurt:
            return

        if event.type == pygame.KEYDOWN and event.key == pygame.K_w:
            self.jump.trigger()

    def update(self, dt: float):
        """Update continuous movement, jump physics, and hurt timers."""
        self.hurt_state.update(dt)
        if self.hurt_state.is_hurt:
            return  # Freeze movement while hurt

        keys = pygame.key.get_pressed()
        if keys[pygame.K_a]:  # Left
            self.pos.x -= self.config.speed * dt
        if keys[pygame.K_d]:  # Right
            self.pos.x += self.config.speed * dt

        if self.jump.update(dt):
            self.pos.y = self.config.spawn_pos.y

    def draw(self, screen):
        """Draw the player, hiding intermittently if hurt to create a flash effect."""
        if self.hurt_state.is_hurt and not self.hurt_state.flash_visible:
            return

        draw_pos = self.pos.copy()
        draw_pos.y -= self.jump.z
        pygame.draw.circle(screen, Colors.RED, draw_pos, self.config.radius)

    def draw_hud(self, screen):
        """Delegate HUD rendering to HeadsUpDisplay."""
        self.hud.draw(screen)
