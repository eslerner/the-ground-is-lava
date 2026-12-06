"""Unit tests for the shared row of menu buttons."""

import pygame
import pytest

from config.configs import ButtonRowStyle
from config.data_structs import PygameColorName
from ui.button_row import CenteredButtonRow

HIGHLIGHT = (255, 120, 30)


@pytest.fixture(name="row")
def fixture_row(config) -> CenteredButtonRow:
    """Three 100x40 buttons, 20 apart, centred on y=200, middle one selected."""
    del config  # only needed to start pygame
    style = ButtonRowStyle((100, 40), 20, 200, 20, HIGHLIGHT)
    return CenteredButtonRow(["A", "B", "C"], style, selected_index=1)


def test_buttons_are_centred_with_the_gap_between(row):
    """The row sits in the middle of the screen, left to right."""
    rects = row.button_rects(1280)
    assert [r.size for r in rects] == [(100, 40)] * 3
    assert rects[1].left - rects[0].right == 20
    assert rects[1].centerx == 640
    assert all(r.centery == 200 for r in rects)


def test_index_at_finds_the_button_under_a_point(row):
    """A point on a button gives its index; anywhere else gives None."""
    rects = row.button_rects(1280)
    assert row.button_index_at(rects[2].center, 1280) == 2
    assert row.button_index_at((5, 5), 1280) is None


def _color(screen: pygame.Surface, pos) -> tuple[int, int, int]:
    return tuple(screen.get_at(pos))[:3]


def test_enabled_row_fills_only_the_selected_button(row):
    """The selected button is filled with the highlight colour."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    row.draw(screen)
    rects = row.button_rects(1280)
    assert _color(screen, (rects[1].left + 10, rects[1].centery)) == HIGHLIGHT
    assert _color(screen, (rects[0].left + 10, rects[0].centery)) == (0, 0, 0)


def test_disabled_button_is_grey_and_unfilled(row):
    """A disabled button has a grey outline and no highlight, even if selected."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    row.draw(screen, disabled={1})
    rect = row.button_rects(1280)[1]
    assert _color(screen, (rect.left + 10, rect.centery)) == (0, 0, 0)
    assert (
        _color(screen, (rect.left + 1, rect.centery))
        == tuple(pygame.Color(PygameColorName.GREY))[:3]
    )


def test_other_buttons_stay_white_when_one_is_disabled(row):
    """Disabling one button leaves the rest of the row as it was."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    row.draw(screen, disabled={1})
    rect = row.button_rects(1280)[0]
    assert _color(screen, (rect.left + 1, rect.centery)) == (255, 255, 255)


def test_no_selection_highlights_nothing(row):
    """selected_index -1 draws every button unfilled."""
    row.selected_index = -1
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    row.draw(screen)
    for rect in row.button_rects(1280):
        assert _color(screen, (rect.left + 10, rect.centery)) == (0, 0, 0)
