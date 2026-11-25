"""Module for things related to the Heads Up Display."""

from pathlib import Path

import pygame

from data_structs import Colors


class HeadsUpDisplay:
    """Main class for HUD and game state text overlays."""

    game_over_duration = 2.0

    def __init__(self, max_lives: int = 3):
        self.max_lives = max_lives
        self.lives = max_lives
        self.game_over_timer = 0.0

        base_dir = Path(__file__).resolve().parent.parent
        heart_path = base_dir / "assets" / "images" / "heart.png"

        raw_heart = pygame.image.load(heart_path).convert_alpha()
        self.heart_img = pygame.transform.smoothscale(raw_heart, (28, 28))

        self.empty_heart_img = self.heart_img.copy()
        self.empty_heart_img.set_alpha(80)

        self.title_font = pygame.font.SysFont("arial", 72, bold=True)
        self.prompt_font = pygame.font.SysFont("arial", 36)

    def reset(self):
        """Restore full lives and reset overlay timers for a new game."""
        self.lives = self.max_lives
        self.game_over_timer = 0.0

    def lose_life(self):
        """Decrement lives by 1 without dropping below 0."""
        self.lives = max(0, self.lives - 1)

    def trigger_game_over(self):
        """Start the 10-second Game Over fade timer."""
        self.game_over_timer = self.game_over_duration

    def update(self, dt: float):
        """Count down the Game Over fade timer."""
        if self.game_over_timer > 0:
            self.game_over_timer = max(0.0, self.game_over_timer - dt)

    def draw(self, screen):
        """Draw heart icons in the top-left corner."""
        for i in range(self.max_lives):
            x = 30 + (i * 45)
            y = 35
            img = self.heart_img if i < self.lives else self.empty_heart_img
            rect = img.get_rect(center=(x, y))
            screen.blit(img, rect)

    def draw_overlay(self, screen, phase: str):
        """Draw start prompt or fading Game Over -> restart prompt."""
        center = (screen.get_width() // 2, screen.get_height() // 2 - 40)

        if phase == "START":
            self._draw_centered_text(
                screen, "PRESS SPACE TO PLAY", self.prompt_font, center
            )
        elif phase == "GAME_OVER":
            if self.game_over_timer > 0:
                alpha = int(255 * (self.game_over_timer / self.game_over_duration))
                self._draw_centered_text(
                    screen, "GAME OVER", self.title_font, center, alpha=alpha
                )
            else:
                self._draw_centered_text(
                    screen, "PRESS SPACE TO PLAY", self.prompt_font, center
                )

    @staticmethod
    def _draw_centered_text(
        screen: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        center: tuple[int, int],
        alpha: int = 255,
    ):
        """Render text onto a surface with optional alpha and blit it centered."""
        surf = font.render(text, True, Colors.WHITE)
        surf.set_alpha(alpha)
        rect = surf.get_rect(center=center)
        screen.blit(surf, rect)
