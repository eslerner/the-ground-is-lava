"""Unit tests for drawing centred text."""

import pygame
import pytest

from ui.text import draw_centered_text


@pytest.mark.usefixtures("config")
def test_text_is_drawn_around_the_centre():
    """Text lands around the centre point, and nowhere far from it."""
    screen = pygame.Surface((400, 200))
    font = pygame.font.SysFont("arial", 30, bold=True)
    draw_centered_text(screen, "HELLO", font, (200, 100))
    mask = pygame.mask.from_threshold(screen, (255, 255, 255), (1, 1, 1, 255))
    rects = mask.get_bounding_rects()
    rect = rects[0].unionall(rects[1:])
    assert abs(rect.centerx - 200) <= 3 and abs(rect.centery - 100) <= 6
    assert screen.get_at((5, 5))[:3] == (0, 0, 0)


@pytest.mark.usefixtures("config")
def test_alpha_fades_the_text():
    """Half alpha blends the text with what's underneath."""
    screen = pygame.Surface((400, 200))
    font = pygame.font.SysFont("arial", 60, bold=True)
    draw_centered_text(screen, "I", font, (200, 100), alpha=128)
    brightest = max(
        screen.get_at((x, y))[0] for x in range(180, 220) for y in range(70, 130)
    )
    assert 100 < brightest < 160
