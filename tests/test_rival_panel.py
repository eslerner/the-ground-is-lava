"""Unit tests for the rival's progress line and the race result."""

import pygame
import pytest

from config.configs import RaceResultText
from config.data_structs import RaceOutcome
from network.lobby import LobbySnapshot, RivalProgress
from ui.rival_panel import RivalStatusPanel


@pytest.fixture(name="panel")
def fixture_panel(config) -> RivalStatusPanel:
    """A rival panel with the default text."""
    del config  # only needed to start pygame
    return RivalStatusPanel()


@pytest.mark.parametrize(
    ("rival", "expected"),
    [
        (None, "RIVAL: getting ready"),
        (RivalProgress(score=12, lives=2), "RIVAL: 12  -  LIVES: 2"),
        (RivalProgress(score=30, finished=True), "RIVAL: out at 30"),
        (RivalProgress(score=30, finished=True, connected=False), "RIVAL: out at 30"),
        (RivalProgress(score=5, lives=1, connected=False), "RIVAL: left the game"),
    ],
)
def test_rival_line(panel, rival, expected):
    """The rival line follows their race: playing, out, or gone."""
    assert panel.rival_status_line(rival) == expected


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        (None, "Waiting for your rival to finish..."),
        (RaceOutcome.WON, "YOU WIN!"),
        (RaceOutcome.LOST, "YOU LOSE"),
        (RaceOutcome.TIED, "IT'S A TIE!"),
    ],
)
def test_result_line(panel, outcome, expected):
    """The result comes from the lobby, or a wait message until it's known."""
    assert panel.race_result_line(LobbySnapshot(outcome=outcome)) == expected


@pytest.mark.parametrize("outcome", list(RaceOutcome))
def test_every_outcome_has_a_headline(outcome):
    """RaceResultText has a field for each outcome."""
    assert RaceResultText().headline_for_outcome(outcome)


def _white_in(screen: pygame.Surface, area: pygame.Rect) -> int:
    return pygame.mask.from_threshold(
        screen.subsurface(area), (255, 255, 255), (1, 1, 1, 255)
    ).count()


def test_status_is_drawn_top_right(panel):
    """The rival line sits under the score, in the top-right corner."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    panel.draw_rival_status(screen, RivalProgress(score=3, lives=3))
    assert _white_in(screen, pygame.Rect(900, 55, 380, 40)) > 0
    assert _white_in(screen, pygame.Rect(0, 55, 600, 40)) == 0


def test_result_is_drawn_under_game_over(panel):
    """The result sits just below the middle of the screen."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    panel.draw_race_result(screen, LobbySnapshot(outcome=RaceOutcome.WON))
    assert _white_in(screen, pygame.Rect(440, 360, 400, 60)) > 0
