"""Unit tests for the HeadsUpDisplay (HUD) class."""

import os

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame  # pylint: disable=wrong-import-position

from src.hud import HeadsUpDisplay  # pylint: disable=wrong-import-position


def _init_headless_pygame() -> pygame.Surface:
    """Initialize Pygame in headless mode and return a dummy screen surface."""
    pygame.init()
    return pygame.display.set_mode((1280, 720))


def test_hud_initialization_and_assets():
    """Verify HUD initializes with full lives and properly scaled heart surfaces."""
    _init_headless_pygame()
    hud = HeadsUpDisplay(max_lives=3)

    assert hud.max_lives == 3
    assert hud.lives == 3
    assert hud.heart_img.get_size() == (28, 28)
    assert hud.empty_heart_img.get_size() == (28, 28)
    assert hud.empty_heart_img.get_alpha() == 80


def test_hud_lose_life_and_floor():
    """Verify lose_life decrements lives by 1 and never drops below 0."""
    _init_headless_pygame()
    hud = HeadsUpDisplay(max_lives=2)

    hud.lose_life()
    assert hud.lives == 1

    hud.lose_life()
    assert hud.lives == 0

    # Calling lose_life again at 0 should stay at 0
    hud.lose_life()
    assert hud.lives == 0


def test_hud_draw_renders_hearts():
    """Verify draw() blits heart icons onto the screen surface at expected coordinates."""
    screen = _init_headless_pygame()
    screen.fill((0, 0, 0))  # Start with a solid black background
    hud = HeadsUpDisplay(max_lives=3)
    hud.lose_life()  # 2 full hearts, 1 empty heart

    hud.draw(screen)

    # Confirm non-black pixels were drawn at the center of the first heart (30, 35)
    drawn_pixel = screen.get_at((30, 35))
    assert (drawn_pixel.r, drawn_pixel.g, drawn_pixel.b) != (0, 0, 0)
