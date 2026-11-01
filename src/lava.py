"""Module for the moving lava hazard."""

import pygame
from data_structs import Colors


class Lava:
    def __init__(self, screen_width: int, ground_y: float, config: dict):
        self.screen_width = screen_width
        
        self.width = config.get("lava_width", 40)
        self.height = config.get("lava_height", 50)
        self.speed = config.get("lava_speed", 350.0)
        
        self.ground_y = ground_y
        self.reset()

    def reset(self):
        """Reset lava position off-screen to the left and pause before next spawn."""
        self.x = -self.width - 100
        self.y = self.ground_y - self.height
        self.active = False
        self.spawn_timer = 2.5  # Seconds between lava waves

    def update(self, dt: float):
        """Move lava across the screen from left to right."""
        if not self.active:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.active = True
                self.x = -self.width
        else:
            self.x += self.speed * dt
            # Reset if it scrolls past the right side of the screen
            if self.x > self.screen_width:
                self.reset()

    def check_collision(self, player) -> bool:
        """Check if the player hits the lava, taking jump height into account."""
        if not self.active:
            return False

        # Player's visual Y position factoring in their jump height (jump_z)
        player_visual_y = player.pos.y - player.jump_z

        # Player bounding box (circle approximated as a rect)
        player_rect = pygame.Rect(
            player.pos.x - player.radius,
            player_visual_y - player.radius,
            player.radius * 2,
            player.radius * 2,
        )

        # Lava bounding box
        lava_rect = pygame.Rect(self.x, self.y, self.width, self.height)

        return player_rect.colliderect(lava_rect)

    def draw(self, screen):
        """Draw the lava hazard if active."""
        if self.active:
            lava_rect = pygame.Rect(self.x, self.y, self.width, self.height)
            pygame.draw.rect(screen, Colors.ORANGE, lava_rect)
