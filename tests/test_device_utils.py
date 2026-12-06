"""Unit tests for mobile/desktop device detection and tap handling."""

import os
import sys
from enum import StrEnum
from types import SimpleNamespace

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"


import pygame
import pytest

from controls.device_utils import (
    current_screen_width,
    get_pygbag_browser_window,
    get_tap_or_left_click_position,
    is_mobile_user_agent,
    is_phone_or_tablet_browser,
)
from tests.events import click, key


class UserAgent(StrEnum):
    """Real-world browser user-agent strings used as test inputs."""

    IPHONE = (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
    )
    ANDROID = (
        "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
    )
    MAC = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.0 Safari/605.1.15"
    )
    WINDOWS = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )


def _fake_window(user_agent: str, max_touch_points=0, coarse_pointer=False):
    """Build a stand-in for the browser ``window`` object pygbag exposes."""
    media = SimpleNamespace(matches=coarse_pointer)
    return SimpleNamespace(
        navigator=SimpleNamespace(
            userAgent=user_agent, maxTouchPoints=max_touch_points
        ),
        matchMedia=lambda _query: media,
    )


def test_mobile_user_agents_are_detected():
    """Phone and tablet user agents count as mobile."""
    assert is_mobile_user_agent(UserAgent.IPHONE)
    assert is_mobile_user_agent(UserAgent.ANDROID)
    assert is_mobile_user_agent("Mozilla/5.0 (iPad; CPU OS 12_0 like Mac OS X)")


def test_desktop_user_agents_are_not_mobile():
    """Desktop user agents without touch are not mobile."""
    assert not is_mobile_user_agent(UserAgent.WINDOWS)
    assert not is_mobile_user_agent(UserAgent.MAC, max_touch_points=0)


def test_ipados_desktop_user_agent_with_touch_is_mobile():
    """iPadOS reports a Macintosh user agent, but it has multiple touch points."""
    assert is_mobile_user_agent(UserAgent.MAC, max_touch_points=5)


def test_not_in_browser_is_never_phone():
    """Desktop (non-emscripten) builds have no browser window and are not mobile."""
    assert not is_phone_or_tablet_browser()


def test_phone_browser_is_detected():
    """A phone browser window is detected as mobile."""
    assert is_phone_or_tablet_browser(
        _fake_window(UserAgent.IPHONE, max_touch_points=5)
    )
    assert is_phone_or_tablet_browser(
        _fake_window(UserAgent.ANDROID, max_touch_points=5)
    )


def test_desktop_browser_is_not_phone():
    """A regular desktop browser with a mouse is not mobile."""
    assert not is_phone_or_tablet_browser(_fake_window(UserAgent.WINDOWS))


def test_touchscreen_laptop_is_not_phone():
    """A touch laptop whose primary pointer is a mouse stays in desktop mode."""
    window = _fake_window(UserAgent.WINDOWS, max_touch_points=10, coarse_pointer=False)
    assert not is_phone_or_tablet_browser(window)


def test_touch_first_device_with_unknown_user_agent_is_phone():
    """A touch device whose primary pointer is a finger is mobile."""
    window = _fake_window("SomeBrowser/1.0", max_touch_points=5, coarse_pointer=True)
    assert is_phone_or_tablet_browser(window)


def test_bad_browser_values_do_not_crash():
    """Missing navigator or non-numeric touch points fall back to desktop."""
    assert not is_phone_or_tablet_browser(SimpleNamespace())
    assert not is_phone_or_tablet_browser(
        _fake_window(UserAgent.WINDOWS, max_touch_points="oops")
    )


# --- Browser window and press positions -----------------------------------------


def test_browser_window_is_none_on_desktop():
    """Outside pygbag there is no browser window."""
    assert get_pygbag_browser_window() is None


def test_browser_window_comes_from_pygbag(monkeypatch):
    """Inside pygbag, the window is its platform module's window."""
    window = object()
    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setitem(sys.modules, "platform", SimpleNamespace(window=window))
    assert get_pygbag_browser_window() is window
    monkeypatch.setitem(sys.modules, "platform", SimpleNamespace())
    assert get_pygbag_browser_window() is None


@pytest.mark.usefixtures("config")
def test_finger_press_is_scaled_to_the_screen():
    """Finger positions arrive as 0-1 fractions of the screen."""
    event = pygame.event.Event(pygame.FINGERDOWN, x=0.5, y=0.25, finger_id=0)
    assert get_tap_or_left_click_position(event) == (640.0, 180.0)


@pytest.mark.usefixtures("config")
def test_only_real_left_clicks_count():
    """Right clicks and SDL's mouse copy of a tap are not presses."""
    assert get_tap_or_left_click_position(click((10, 20))) == (10, 20)
    assert get_tap_or_left_click_position(click((10, 20), button=3)) is None
    assert get_tap_or_left_click_position(click((10, 20), touch=True)) is None
    assert get_tap_or_left_click_position(key(pygame.K_a)) is None


@pytest.mark.usefixtures("config")
def test_screen_width(monkeypatch):
    """The display's width, or 0 before there is a display."""
    assert current_screen_width() == 1280
    monkeypatch.setattr(pygame.display, "get_surface", lambda: None)
    assert current_screen_width() == 0
