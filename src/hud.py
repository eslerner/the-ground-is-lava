"""Module for things related to the Heads Up Display."""

from pathlib import Path

import pygame


class HeadsUpDisplay:  # pylint: disable=too-few-public-methods
    """Main class for HUD."""

    def __init__(self, max_lives: int = 3):
        self.max_lives = max_lives
        self.lives = max_lives
        base_dir = Path(__file__).resolve().parent.parent
        heart_path = base_dir / "assets" / "images" / "heart.png"

        raw_heart = pygame.image.load(heart_path).convert_alpha()
        self.heart_img = pygame.transform.smoothscale(raw_heart, (28, 28))

        self.empty_heart_img = self.heart_img.copy()
        self.empty_heart_img.set_alpha(80)

    def lose_life(self):
        """Decrement lives by 1 without dropping below 0."""
        self.lives = max(0, self.lives - 1)

    def draw(self, screen):
        """Draw heart icons in the top-left corner."""
        for i in range(self.max_lives):
            x = 30 + (i * 45)
            y = 35
            img = self.heart_img if i < self.lives else self.empty_heart_img
            rect = img.get_rect(center=(x, y))
            screen.blit(img, rect)
