"""Module for the moving lava hazard."""

import pygame

from configs import LavaConfig
from sprites import LavaSprites


class LavaAnimation:
    """Cycles through the lava's bouncy animation frames."""

    def __init__(self, target_size: tuple[int, int], frame_duration: float = 0.1):
        self.sprites = LavaSprites.load(target_size)
        self.frame_index = 0
        self.timer = 0.0
        self.frame_duration = frame_duration

    def update(self, dt: float):
        """Advance to the next frame once the frame duration has elapsed."""
        self.timer += dt
        if self.timer >= self.frame_duration:
            self.timer -= self.frame_duration
            self.frame_index = (self.frame_index + 1) % len(self.sprites.frames)

    def get_current_frame(self) -> pygame.Surface:
        """Return the active animation frame."""
        return self.sprites.frames[self.frame_index]


class Lava:
    """Class representing the moving ground lava hazard."""

    def __init__(self, screen_width: int, ground_y: float, config: dict):
        self.screen_width = screen_width
        self.config = LavaConfig.from_dict(config)

        self.rect = pygame.Rect(0, 0, self.config.width, self.config.height)
        self.rect.bottom = int(ground_y)
        self.x = 0.0
        self.active = False
        self.spawn_timer = 0.0
        self.anim = LavaAnimation((self.config.width, self.config.height))
        self.reset()

    def reset(self):
        """Reset lava position off-screen to the left and pause before next spawn."""
        self.x = float(-self.config.width - 100)
        self.rect.x = int(self.x)
        self.active = False
        self.spawn_timer = self.config.spawn_delay

    def update(self, dt: float, player):
        """Move lava across the screen, freezing while the player is hurt/resetting."""
        if player.hurt_state.is_hurt:
            return

        if not self.active:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.active = True
                self.x = float(-self.config.width)
                self.rect.x = int(self.x)
        else:
            self.x += self.config.speed * dt
            self.rect.x = int(self.x)
            self.anim.update(dt)
            if self.x > self.screen_width:
                self.reset()

    def check_collision(self, player) -> bool:
        """Check if the player hits the lava."""
        if not self.active or player.hurt_state.is_hurt:
            return False

        radius = player.config.radius
        player_visual_y = player.pos.y - player.jump.z

        player_rect = pygame.Rect(
            player.pos.x - radius,
            player_visual_y - radius,
            radius * 2,
            radius * 2,
        )
        return player_rect.colliderect(self.rect)

    def draw(self, screen):
        """Draw the lava hazard if active."""
        if self.active:
            screen.blit(self.anim.get_current_frame(), self.rect)
