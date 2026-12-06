"""Unit tests for entering a friend's join code inside the game."""

import pygame
import pytest

from config.configs import JoinCodePadConfig
from tests.events import click, key, tap, typed
from ui.join_pad import JoinCodePad

WIDTH = 1280


@pytest.fixture(name="pad")
def fixture_pad(config) -> JoinCodePad:
    """An open join pad."""
    del config  # only needed to start pygame
    pad = JoinCodePad()
    pad.open_with_empty_code()
    return pad


def _key_center(pad: JoinCodePad, label: str):
    for row in pad.key_rows:
        if label in row.labels:
            return row.button_rects(WIDTH)[row.labels.index(label)].center
    raise AssertionError(label)


def _action_center(pad: JoinCodePad, index: int):
    return pad.actions.button_rects(WIDTH)[index].center


def test_has_a_key_for_every_character_and_delete(pad):
    """Every character of the alphabet, then DEL, in rows of eight."""
    labels = [label for row in pad.key_rows for label in row.labels]
    assert labels == [*JoinCodePadConfig().code.alphabet, "DEL"]
    assert all(len(row.labels) <= 8 for row in pad.key_rows)
    tops = [row.button_rects(WIDTH)[0].top for row in pad.key_rows]
    assert tops == sorted(tops) and len(set(tops)) == len(tops)


def test_opening_starts_with_an_empty_code(pad):
    """Each time the pad opens, the code starts empty."""
    pad.code = "ABC"
    pad.open_with_empty_code()
    assert pad.code == "" and pad.is_open


@pytest.mark.parametrize("press", [click, tap])
def test_tapping_keys_enters_the_code(pad, press):
    """Character keys add, DEL removes, and the code stops at six."""
    for char in "ABC2345":
        pad.handle_event(press(_key_center(pad, char)))
    assert pad.code == "ABC234"
    assert pad.is_code_complete
    pad.handle_event(press(_key_center(pad, "DEL")))
    assert pad.code == "ABC23"


def test_typing_enters_the_code(pad):
    """Letters (any case) and digits type; others are ignored."""
    for event in [typed("a"), typed("!"), typed("0"), typed("b")]:
        pad.handle_event(event)
    pad.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LSHIFT))
    assert pad.code == "AB"
    pad.handle_event(key(pygame.K_BACKSPACE))
    assert pad.code == "A"


def test_delete_on_an_empty_code_does_nothing(pad):
    """There is nothing to remove."""
    pad.handle_event(key(pygame.K_BACKSPACE))
    assert pad.code == ""


def test_join_only_works_with_a_full_code(pad):
    """JOIN (or ENTER) returns the code once it's complete, and closes the pad."""
    pad.handle_event(typed("A"))
    assert pad.handle_event(click(_action_center(pad, 0))) is None
    assert pad.handle_event(key(pygame.K_RETURN)) is None
    assert pad.is_open
    for char in "BC234":
        pad.handle_event(typed(char))
    assert pad.handle_event(click(_action_center(pad, 0))) == "ABC234"
    assert not pad.is_open


@pytest.mark.parametrize("cancel", ["button", "escape"])
def test_cancel_closes_the_pad(pad, cancel):
    """CANCEL or ESC closes the pad without joining."""
    event = (
        click(_action_center(pad, 1)) if cancel == "button" else key(pygame.K_ESCAPE)
    )
    assert pad.handle_event(event) is None
    assert not pad.is_open


def test_presses_off_the_buttons_do_nothing(pad):
    """Taps between buttons, and other events, change nothing."""
    pad.handle_event(click((5, 5)))
    pad.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(5, 5)))
    assert pad.code == "" and pad.is_open


def _color(screen, pos):
    return tuple(screen.get_at(pos))[:3]


def test_draw_dims_the_screen_and_greys_out_unusable_keys(pad):
    """Empty code: DEL and JOIN are grey; character keys are white."""
    screen = pygame.display.get_surface()
    screen.fill((200, 200, 200))
    pad.draw(screen)
    assert _color(screen, (5, 5))[0] < 60
    grey = tuple(pygame.Color("gray45"))[:3]
    del_rect = pad.key_rows[-1].button_rects(WIDTH)[-1]
    join_rect = pad.actions.button_rects(WIDTH)[0]
    a_rect = pad.key_rows[0].button_rects(WIDTH)[0]
    assert _color(screen, (del_rect.left + 1, del_rect.centery)) == grey
    assert _color(screen, (join_rect.left + 1, join_rect.centery)) == grey
    assert _color(screen, (a_rect.left + 1, a_rect.centery)) == (255, 255, 255)


def test_full_code_lights_up_join(pad):
    """With the whole code entered, JOIN is highlighted."""
    pad.code = "ABC234"
    screen = pygame.display.get_surface()
    pad.draw(screen)
    join_rect = pad.actions.button_rects(WIDTH)[0]
    assert _color(screen, (join_rect.left + 10, join_rect.centery)) == (
        pad.config.layout.actions.highlight_color
    )
