"""Unit tests for mobile/desktop device detection and tap handling."""

import os
from enum import StrEnum
from types import SimpleNamespace

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame

from device_utils import is_mobile_user_agent, is_phone_device, is_tap_event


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
    assert not is_phone_device()


def test_phone_browser_is_detected():
    """A phone browser window is detected as mobile."""
    assert is_phone_device(_fake_window(UserAgent.IPHONE, max_touch_points=5))
    assert is_phone_device(_fake_window(UserAgent.ANDROID, max_touch_points=5))


def test_desktop_browser_is_not_phone():
    """A regular desktop browser with a mouse is not mobile."""
    assert not is_phone_device(_fake_window(UserAgent.WINDOWS))


def test_touchscreen_laptop_is_not_phone():
    """A touch laptop whose primary pointer is a mouse stays in desktop mode."""
    window = _fake_window(UserAgent.WINDOWS, max_touch_points=10, coarse_pointer=False)
    assert not is_phone_device(window)


def test_touch_first_device_with_unknown_user_agent_is_phone():
    """A touch device whose primary pointer is a finger is mobile."""
    window = _fake_window("SomeBrowser/1.0", max_touch_points=5, coarse_pointer=True)
    assert is_phone_device(window)


def test_bad_browser_values_do_not_crash():
    """Missing navigator or non-numeric touch points fall back to desktop."""
    assert not is_phone_device(SimpleNamespace())
    assert not is_phone_device(_fake_window(UserAgent.WINDOWS, max_touch_points="oops"))


def test_finger_down_is_always_a_tap():
    """A finger touch counts as a tap even before mobile mode is enabled."""
    event = pygame.event.Event(pygame.FINGERDOWN, x=0.5, y=0.5)
    assert is_tap_event(event, is_mobile=False)
    assert is_tap_event(event, is_mobile=True)


def test_mouse_click_is_tap_only_on_mobile():
    """Desktop mouse clicks do nothing; on mobile a click is treated as a tap."""
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(0, 0))
    assert not is_tap_event(event, is_mobile=False)
    assert is_tap_event(event, is_mobile=True)


def test_synthetic_touch_mouse_click_is_ignored():
    """The mouse click SDL generates from a touch is not counted a second time."""
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(0, 0), touch=True)
    assert not is_tap_event(event, is_mobile=True)


def test_keyboard_is_not_a_tap():
    """Key presses are never taps."""
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w)
    assert not is_tap_event(event, is_mobile=True)
