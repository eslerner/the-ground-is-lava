"""Module for the Player character class."""

import pygame

from data_structs import Colors
from hud import HeadsUpDisplay
from player_hurt import HurtState


class Player:
    """Class to instantiate a player in the game."""

    def __init__(self, x: float, y: float, config: dict):
        self.spawn_x = x
        self.spawn_y = y
        self.pos = pygame.Vector2(x, y)
        self.baseline_y = y

        # Jump physics state
        self.jump_z = 0.0
        self.jump_vel = 0.0
        self.is_jumping = False

        # Config values
        self.radius = config.get("player_radius", 40)
        self.speed = config.get("player_speed", 300.0)
        self.gravity = config.get("gravity", -1400.0)
        self.jump_power = config.get("jump_power", 520.0)

        # Stats & Sub-states
        self.lives = 3
        self.max_lives = 3
        self.hurt_state = HurtState()
        self.hud = HeadsUpDisplay()

    def take_hit(self):
        """Trigger hurt state, lose a life, and reset position."""
        if self.hurt_state.is_hurt:
            return

        self.lives -= 1
        self.hurt_state.trigger()

        # Reset position
        self.pos.x = self.spawn_x
        self.pos.y = self.spawn_y
        self.baseline_y = self.spawn_y
        self.jump_z = 0.0
        self.jump_vel = 0.0
        self.is_jumping = False

    def handle_event(self, event):
        """Handle individual Pygame events (like jump triggers)."""
        if self.hurt_state.is_hurt:
            return

        if (
            event.type == pygame.KEYDOWN
            and event.key == pygame.K_w
            and not self.is_jumping
        ):
            self.is_jumping = True
            self.jump_vel = self.jump_power

    def update(self, dt: float):
        """Update continuous movement, jump physics, and hurt timers."""
        self.hurt_state.update(dt)
        if self.hurt_state.is_hurt:
            return  # Freeze movement while hurt

        keys = pygame.key.get_pressed()
        if keys[pygame.K_a]:  # Left
            self.pos.x -= self.speed * dt
        if keys[pygame.K_d]:  # Right
            self.pos.x += self.speed * dt

        # Jump physics
        if self.is_jumping:
            self.jump_vel += self.gravity * dt
            self.jump_z += self.jump_vel * dt
            if self.jump_z <= 0:
                self.jump_z = 0.0
                self.jump_vel = 0.0
                self.is_jumping = False
                self.pos.y = self.baseline_y

    def draw(self, screen):
        """Draw the player, hiding intermittently if hurt to create a flash effect."""
        if self.hurt_state.is_hurt and not self.hurt_state.flash_visible:
            return

        draw_pos = self.pos.copy()
        draw_pos.y -= self.jump_z
        pygame.draw.circle(screen, Colors.RED, draw_pos, self.radius)

    def draw_hud(self, screen):
        """Draw 3 placeholder heart icons in the top-left corner."""
        for i in range(self.max_lives):
            x = 30 + (i * 45)
            y = 35
            img = self.hud.heart_img if i < self.lives else self.hud.empty_heart_img
            rect = img.get_rect(center=(x, y))
            screen.blit(img, rect)
