"""Unit tests for the HeadsUpDisplay (HUD) class."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame  # pylint: disable=wrong-import-position

from config.configs import (  # pylint: disable=wrong-import-position
    HudConfig,
    MobileTouchZonesConfig,
    TouchZoneGuidesConfig,
)
from ui.hud import HeadsUpDisplay  # pylint: disable=wrong-import-position


def _init_headless_pygame() -> pygame.Surface:
    """Initialize Pygame in headless mode and return a dummy screen surface."""
    pygame.init()
    return pygame.display.set_mode((1280, 720))


def _has_non_black_pixels(screen: pygame.Surface) -> bool:
    """Return True if any pixel on the screen is not pure black."""
    rect = pygame.Rect(0, 0, screen.get_width(), screen.get_height())
    return pygame.transform.threshold(
        dest_surface=None,
        surface=screen,
        search_color=(0, 0, 0),
        threshold=(0, 0, 0, 0),
        set_behavior=0,
    ) < (rect.width * rect.height)


def test_hud_initialization_and_assets():
    """Verify HUD initializes with full lives and properly scaled heart surfaces."""
    _init_headless_pygame()
    hud = HeadsUpDisplay(HudConfig(max_lives=3))

    assert hud.max_lives == 3
    assert hud.lives == 3
    assert hud.game_over_timer == 0.0
    assert hud.assets.heart_img.get_size() == (28, 28)
    assert hud.assets.empty_heart_img.get_size() == (28, 28)
    assert hud.assets.empty_heart_img.get_alpha() == 80


def test_hud_lose_life_and_floor():
    """Verify lose_life decrements lives by 1 and never drops below 0."""
    _init_headless_pygame()
    hud = HeadsUpDisplay(HudConfig(max_lives=2))

    hud.lose_life()
    assert hud.lives == 1

    hud.lose_life()
    assert hud.lives == 0

    # Calling lose_life again at 0 should stay at 0
    hud.lose_life()
    assert hud.lives == 0


def test_hud_game_over_timer_and_reset():
    """Verify start_game_over_fade starts the 10s countdown,
    clamps at 0, and reset_for_new_game restores state."""
    _init_headless_pygame()
    hud = HeadsUpDisplay(HudConfig(max_lives=3, game_over_duration=10))
    hud.lose_life()
    hud.start_game_over_fade()
    assert hud.game_over_timer == 10

    # Advance 4 seconds
    hud.update(4.0)
    assert hud.game_over_timer == 10 - 4.0

    # Advance past remaining duration to verify it clamps cleanly at 0.0
    hud.update(10.0)
    assert hud.game_over_timer == 0.0

    # Reset should restore full lives and clear the timer
    hud.start_game_over_fade()
    hud.reset_for_new_game()
    assert hud.lives == 3
    assert hud.game_over_timer == 0.0


def test_hud_draw_renders_hearts():
    """Verify draw() blits heart icons onto the screen surface at expected coordinates."""
    screen = _init_headless_pygame()
    screen.fill((0, 0, 0))
    hud = HeadsUpDisplay(HudConfig(max_lives=3))
    hud.lose_life()

    hud.draw(screen)

    drawn_pixel = screen.get_at((30, 35))
    assert (drawn_pixel.r, drawn_pixel.g, drawn_pixel.b) != (0, 0, 0)


def test_hud_draw_overlay_phases():
    """The HUD overlay only shows the fading GAME OVER title.

    The start and post-Game Over screens are drawn by the difficulty menu.
    """
    screen = _init_headless_pygame()
    hud = HeadsUpDisplay()

    # 1. START phase: the difficulty menu draws, not the HUD
    screen.fill((0, 0, 0))
    hud.draw_touch_guides_or_game_over_title(screen, "START")
    assert not _has_non_black_pixels(screen), "START is left to the difficulty menu"

    # 2. GAME_OVER with active timer should draw fading "GAME OVER"
    screen.fill((0, 0, 0))
    hud.start_game_over_fade()
    hud.update(1.0)
    hud.draw_touch_guides_or_game_over_title(screen, "GAME_OVER")
    assert _has_non_black_pixels(screen), "Active GAME_OVER overlay should draw text"

    # 3. GAME_OVER once faded: the difficulty menu takes over
    screen.fill((0, 0, 0))
    hud.update(10.0)
    hud.draw_touch_guides_or_game_over_title(screen, "GAME_OVER")
    assert not _has_non_black_pixels(screen), "Faded GAME_OVER is left to the menu"

    # 4. PLAYING phase on desktop should draw nothing
    screen.fill((0, 0, 0))
    hud.draw_touch_guides_or_game_over_title(screen, "PLAYING")
    assert not _has_non_black_pixels(screen), "PLAYING phase should not draw an overlay"


def test_hud_uses_injected_lives():
    """Starting lives come from HudConfig, and reset restores them."""
    _init_headless_pygame()
    hud = HeadsUpDisplay(HudConfig(max_lives=5))
    assert hud.max_lives == hud.lives == 5
    hud.lose_life()
    hud.reset_for_new_game()
    assert hud.lives == 5


def test_hud_defaults_match_the_original_game():
    """With no config the HUD keeps 3 lives and a 2 second Game Over fade."""
    _init_headless_pygame()
    hud = HeadsUpDisplay()
    assert hud.max_lives == 3
    assert hud.config.game_over_duration == 2.0


def test_touch_hints_use_injected_size():
    """The crouch button is drawn where its TouchZoneGuidesConfig says."""
    _init_headless_pygame()
    hints = TouchZoneGuidesConfig(action_button_radius=30, margin=10)
    hud = HeadsUpDisplay(HudConfig(touch_hints=hints), is_mobile=True)
    surface = pygame.Surface((400, 300))
    surface.fill((0, 0, 0))
    hud.draw_touch_guides_or_game_over_title(surface, "PLAYING")
    # Right edge of the ring sits `margin` px in from the right, level with centre.
    assert surface.get_at((400 - 10 - 2, 300 - 40)) != (0, 0, 0, 255)


def test_touch_hints_put_the_jump_button_above_the_injected_crouch_line():
    """The jump button sits just above where the touch zones start crouching."""
    _init_headless_pygame()
    hints = TouchZoneGuidesConfig(action_button_radius=30, margin=10)
    zones = MobileTouchZonesConfig(crouch_zone_start_y=0.5)
    hud = HeadsUpDisplay(
        HudConfig(touch_hints=hints), is_mobile=True, touch_zones=zones
    )
    surface = pygame.Surface((400, 300))
    surface.fill((0, 0, 0))
    hud.draw_touch_guides_or_game_over_title(surface, "PLAYING")
    # Crouch line at y=150, so the jump button's centre is 40px above it.
    assert surface.get_at((400 - 10 - 2, 150 - 40)) != (0, 0, 0, 255)
    assert surface.get_at((300, 150)) != (0, 0, 0, 255), "Jump/crouch divider"
