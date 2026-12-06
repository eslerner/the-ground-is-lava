"""Module for things related to the Heads Up Display."""

from dataclasses import dataclass, field
from pathlib import Path

import pygame

from config.configs import HudConfig, TouchHintsConfig
from config.data_structs import Colors


@dataclass
class ScoreTracker:
    """Tracks survival points earned over active play time."""

    score: int = 0
    _accumulator: float = field(default=0.0, repr=False)

    def update(self, dt: float, *, active: bool) -> None:
        """Advance elapsed time and award 1 point per full second while active."""
        if not active:
            return
        self._accumulator += dt
        points = int(self._accumulator)
        if points > 0:
            self.score += points
            self._accumulator -= points

    def add_points(self, points: int) -> None:
        """Add a positive number of bonus points to the current score."""
        if points > 0:
            self.score += points

    def reset(self) -> None:
        """Reset the score and fractional second accumulator to zero."""
        self.score = 0
        self._accumulator = 0.0


class HudAssets:
    """Loads and manages sprites and fonts used by the HUD."""

    def __init__(self, assets_dir: Path) -> None:
        """Load heart sprites and initialize HUD fonts from the assets directory."""
        raw_heart = pygame.image.load(
            assets_dir / "images" / "heart.png"
        ).convert_alpha()
        self.heart_img = pygame.transform.smoothscale(raw_heart, (28, 28))

        self.empty_heart_img = self.heart_img.copy()
        self.empty_heart_img.set_alpha(80)

        self.title_font = pygame.font.SysFont("arial", 72, bold=True)
        self.hud_font = pygame.font.SysFont("arial", 28, bold=True)
        self.hint_font = pygame.font.SysFont("arial", 26)

    def get_heart_sprite(self, *, filled: bool) -> pygame.Surface:
        """Return either the full or dimmed heart surface."""
        return self.heart_img if filled else self.empty_heart_img

    def render_hud_text(self, text: str, color: str = Colors.WHITE) -> pygame.Surface:
        """Render a string using the standard HUD font."""
        return self.hud_font.render(text, True, color)


class TouchHints:
    """Faint on-screen guides for the touch zones: move left, jump right."""

    def __init__(self, font: pygame.font.Font, config: TouchHintsConfig) -> None:
        self.font = font
        self.config = config
        self._overlay: pygame.Surface | None = None

    def overlay(self, size: tuple[int, int]) -> pygame.Surface:
        """Return the guide overlay, built once per screen size."""
        if self._overlay is None or self._overlay.get_size() != size:
            self._overlay = self._build(size)
        return self._overlay

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the guides over the whole screen."""
        screen.blit(self.overlay(screen.get_size()), (0, 0))

    def _build(self, size: tuple[int, int]) -> pygame.Surface:
        width, height = size
        overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        hint = (255, 255, 255, self.config.alpha)

        # Divider between the two halves, along the lower (play) area only.
        pygame.draw.line(
            overlay, hint, (width // 2, height // 2), (width // 2, height), 2
        )

        # Jump button on the right.
        radius = self.config.jump_button_radius
        inset = radius + self.config.margin
        jump_center = (width - inset, height - inset)
        pygame.draw.circle(overlay, hint, jump_center, radius, width=4)
        jump_text = self.font.render("JUMP", True, hint)
        overlay.blit(jump_text, jump_text.get_rect(center=jump_center))

        # Drag hint on the left.
        move_text = self.font.render("<  DRAG TO MOVE  >", True, hint)
        move_center = (width // 4, jump_center[1])
        overlay.blit(move_text, move_text.get_rect(center=move_center))
        return overlay


class HeadsUpDisplay:
    """Main class for HUD, survival score tracking, and game state text overlays."""

    def __init__(
        self, config: HudConfig | None = None, *, is_mobile: bool = False
    ) -> None:
        """Initialize lives, overlay state, score tracking, and HUD assets."""
        self.config = config or HudConfig()
        self.lives = self.config.max_lives
        self.game_over_timer = 0.0
        self.is_mobile = is_mobile
        self.score_tracker = ScoreTracker()

        assets_dir = Path(__file__).resolve().parent.parent / "assets"
        self.assets = HudAssets(assets_dir)
        self.touch_hints = TouchHints(self.assets.hint_font, self.config.touch_hints)

    @property
    def max_lives(self) -> int:
        """Lives at the start of a game."""
        return self.config.max_lives

    @property
    def score(self) -> int:
        """Return the current survival score."""
        return self.score_tracker.score

    def reset(self) -> None:
        """Restore full lives, reset score, and clear overlay timers for a new game."""
        self.lives = self.max_lives
        self.game_over_timer = 0.0
        self.score_tracker.reset()

    def lose_life(self) -> None:
        """Decrement lives by 1 without dropping below 0."""
        self.lives = max(0, self.lives - 1)

    def trigger_game_over(self) -> None:
        """Start the Game Over fade timer."""
        self.game_over_timer = self.config.game_over_duration

    def update(self, dt: float, *, active_gameplay: bool = True) -> None:
        """Advance survival score during active play and count down Game Over fade."""
        self.score_tracker.update(dt, active=active_gameplay and self.lives > 0)

        if self.game_over_timer > 0:
            self.game_over_timer = max(0.0, self.game_over_timer - dt)

    def draw(self, screen: pygame.Surface) -> None:
        """Draw heart icons in the top-left corner and the current score in the top-right."""
        for i in range(self.max_lives):
            x = 30 + (i * 45)
            y = 35
            img = self.assets.get_heart_sprite(filled=i < self.lives)
            rect = img.get_rect(center=(x, y))
            screen.blit(img, rect)

        score_surf = self.assets.render_hud_text(f"SCORE: {self.score}")
        score_rect = score_surf.get_rect(topright=(screen.get_width() - 30, 20))
        screen.blit(score_surf, score_rect)

    def draw_overlay(self, screen: pygame.Surface, phase: str) -> None:
        """Draw touch guides in play, or the fading GAME OVER title.

        The start screen and the post-Game Over screen belong to the
        difficulty menu, which draws itself.
        """
        if phase == "PLAYING":
            if self.is_mobile:
                self.touch_hints.draw(screen)
        elif phase == "GAME_OVER" and self.game_over_timer > 0:
            center = (screen.get_width() // 2, screen.get_height() // 2 - 40)
            fade = self.game_over_timer / self.config.game_over_duration
            alpha = int(255 * fade)
            self._draw_centered_text(
                screen, "GAME OVER", self.assets.title_font, center, alpha=alpha
            )

    @staticmethod
    def _draw_centered_text(
        screen: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        center: tuple[int, int],
        alpha: int = 255,
    ) -> None:
        """Render text onto a surface with optional alpha and blit it centered."""
        surf = font.render(text, True, Colors.WHITE)
        surf.set_alpha(alpha)
        rect = surf.get_rect(center=center)
        screen.blit(surf, rect)
