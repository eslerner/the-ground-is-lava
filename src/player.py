"""Module for the Player character class."""

import pygame
from data_structs import Colors
from config import GRAVITY, JUMP_POWER


class Player:
    def __init__(self, x: float, y: float):
        self.pos = pygame.Vector2(x, y)
        self.baseline_y = y  # Store the ground Y coordinate
        self.jump_z = 0.0
        self.jump_vel = 0.0
        self.is_jumping = False
        self.radius = 40
        self.speed = 300.0
        
        # Lives system configuration
        self.lives = 3
        self.max_lives = 3

    def handle_event(self, event):
        """Handle individual Pygame events (like jump triggers)."""
        if (
            event.type == pygame.KEYDOWN
            and event.key == pygame.K_w
            and not self.is_jumping
        ):
            self.is_jumping = True
            self.jump_vel = JUMP_POWER

    def update(self, dt: float):
        """Update continuous movement and jump physics."""
        keys = pygame.key.get_pressed()
        if keys[pygame.K_a]:  # Left
            self.pos.x -= self.speed * dt
        if keys[pygame.K_d]:  # Right
            self.pos.x += self.speed * dt

        # Jump physics
        if self.is_jumping:
            self.jump_vel += GRAVITY * dt
            self.jump_z += self.jump_vel * dt
            if self.jump_z <= 0:
                self.jump_z = 0.0
                self.jump_vel = 0.0
                self.is_jumping = False
                self.pos.y = self.baseline_y  # Snap back to exact starting Y

    def draw(self, screen):
        """Draw the player onto the screen, offsetting by jump height."""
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
