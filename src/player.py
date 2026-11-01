"""Module for the Player character class."""

import pygame
from data_structs import Colors


class Player:
    def __init__(self, x: float, y: float, config: dict):
        self.spawn_x = x
        self.spawn_y = y
        self.pos = pygame.Vector2(x, y)
        self.baseline_y = y
        self.jump_z = 0.0
        self.jump_vel = 0.0
        self.is_jumping = False
        
        self.radius = config.get("player_radius", 40)
        self.speed = config.get("player_speed", 300.0)
        self.gravity = config.get("gravity", -1400.0)
        self.jump_power = config.get("jump_power", 520.0)
        
        self.lives = 3
        self.max_lives = 3

        # Hurt / Flash state variables
        self.is_hurt = False
        self.hurt_timer = 0.0
        self.hurt_duration = 1.2  # Duration of the flash and reset pause in seconds
        self.flash_interval = 0.15 # Speed of the flashing effect
        self.flash_elapsed = 0.0
        self.flash_visible = True

    def take_hit(self):
        """Trigger hurt state, lose a life, reset position, and pause lava."""
        if self.is_hurt:
            return  # Prevent multi-hits during the flash animation
            
        self.lives -= 1
        self.is_hurt = True
        self.hurt_timer = self.hurt_duration
        
        # Reset position to the middle/spawn point
        self.pos.x = self.spawn_x
        self.pos.y = self.spawn_y
        self.baseline_y = self.spawn_y
        self.jump_z = 0.0
        self.jump_vel = 0.0
        self.is_jumping = False

    def handle_event(self, event):
        """Handle individual Pygame events (like jump triggers)."""
        # Disable jumping while hurt/resetting
        if self.is_hurt:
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
        if self.is_hurt:
            self.hurt_timer -= dt
            self.flash_elapsed += dt
            if self.flash_elapsed >= self.flash_interval:
                self.flash_visible = not self.flash_visible
                self.flash_elapsed = 0.0
            
            if self.hurt_timer <= 0:
                self.is_hurt = False
                self.flash_visible = True
            return  # Freeze regular movement controls while hurt/resetting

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
        if self.is_hurt and not self.flash_visible:
            return  # Skip drawing this frame to flash

        draw_pos = self.pos.copy()
        draw_pos.y -= self.jump_z
        pygame.draw.circle(screen, Colors.RED, draw_pos, self.radius)

    def draw_hud(self, screen):
        """Draw 3 placeholder heart icons in the top-left corner."""
        for i in range(self.max_lives):
            x = 30 + (i * 45)
            y = 35
            color = Colors.RED if i < self.lives else Colors.DARKGREY
            pygame.draw.circle(screen, color, (x, y), 14)
