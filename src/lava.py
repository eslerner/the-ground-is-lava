"""Module for the moving lava hazard."""

import pygame

from data_structs import Colors


class Lava:
    def __init__(self, screen_width: int, ground_y: float, config: dict):
        self.screen_width = screen_width
        self.width = config.get("lava_width", 45)
        self.height = config.get("lava_height", 50)
        self.speed = config.get("lava_speed", 400.0)

        self.ground_y = ground_y
        self.reset()

    def reset(self):
        """Reset lava position off-screen to the left and pause before next spawn."""
        self.x = -self.width - 100
        self.y = self.ground_y - self.height
        self.active = False
        self.spawn_timer = 2.5

    def update(self, dt: float, player):
        """Move lava across the screen, freezing while the player is hurt/resetting."""
        if player.hurt_state.is_hurt:
            return  # Pause lava movement and spawning until player recovery is complete

        if not self.active:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.active = True
                self.x = -self.width
        else:
            self.x += self.speed * dt
            if self.x > self.screen_width:
                self.reset()

    def check_collision(self, player) -> bool:
        """Check if the player hits the lava."""
        if not self.active or player.hurt_state.is_hurt:
            return False

        player_visual_y = player.pos.y - player.jump_z

        player_rect = pygame.Rect(
            player.pos.x - player.radius,
            player_visual_y - player.radius,
            player.radius * 2,
            player.radius * 2,
        )

        lava_rect = pygame.Rect(self.x, self.y, self.width, self.height)

        return player_rect.colliderect(lava_rect)

    def draw(self, screen):
        """Draw the lava hazard if active."""
        if self.active:
            lava_rect = pygame.Rect(self.x, self.y, self.width, self.height)
            pygame.draw.rect(screen, Colors.ORANGE, lava_rect)
