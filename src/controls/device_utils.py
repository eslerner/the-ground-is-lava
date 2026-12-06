"""Helpers for detecting mobile/touch devices in browser and desktop builds."""

import sys
from typing import Any, cast

import pygame

from config.data_structs import MobileUserAgentToken


def _is_running_in_browser() -> bool:
    """Return True when running inside a browser WebAssembly/Emscripten runtime."""
    return cast(str, sys.platform) == "emscripten"


def get_pygbag_browser_window() -> Any:
    """Return the pygbag browser window object, or None outside the browser."""
    if not _is_running_in_browser():
        return None
    try:
        import platform  # pylint: disable=import-outside-toplevel

        return getattr(platform, "window", None)
    except Exception:  # pylint: disable=broad-except
        return None


def _js_value_to_float(value: Any) -> float:
    """Convert a JS value to a float, treating missing/invalid values as 0."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def is_mobile_user_agent(user_agent: str, max_touch_points: float = 0) -> bool:
    """Return True if the user agent string belongs to a phone or tablet.

    iPadOS 13+ reports a desktop "Macintosh" user agent, so a Mac that also
    reports multiple touch points is treated as an iPad.
    """
    ua = user_agent.lower()
    if any(token in ua for token in MobileUserAgentToken):
        return True
    return "macintosh" in ua and max_touch_points > 1


def _primary_pointer_is_finger(window: Any) -> bool:
    """Return True if the browser's primary pointer is a finger (touch-first)."""
    try:
        return bool(window.matchMedia("(pointer: coarse)").matches)
    except Exception:  # pylint: disable=broad-except
        return False


def is_phone_or_tablet_browser(window: Any = None) -> bool:
    """Detect whether the game is running in a phone / tablet browser.

    Desktop (non-browser) builds are never treated as mobile. Pass ``window`` to
    check a specific browser window object; by default the pygbag one is used.
    """
    if window is None:
        window = get_pygbag_browser_window()
    if window is None:
        return False

    try:
        navigator = getattr(window, "navigator", None)
        user_agent = str(getattr(navigator, "userAgent", "") or "")
        max_touch = _js_value_to_float(getattr(navigator, "maxTouchPoints", 0))
    except Exception:  # pylint: disable=broad-except
        return False

    if is_mobile_user_agent(user_agent, max_touch):
        return True
    # A touch-capable device whose primary pointer is a finger, not a mouse.
    # (Touchscreen laptops report touch points but a "fine" mouse pointer.)
    return max_touch > 0 and _primary_pointer_is_finger(window)


def is_finger_down_event(event: pygame.event.Event) -> bool:
    """Return True for a finger touching the screen."""
    return event.type == pygame.FINGERDOWN


def current_screen_width() -> int:
    """Width of the game screen (0 before the display is set up)."""
    surface = pygame.display.get_surface()
    return surface.get_width() if surface else 0


def get_tap_or_left_click_position(
    event: pygame.event.Event,
) -> tuple[float, float] | None:
    """Screen position of a finger press or real left click, else None.

    SDL's mouse copy of a finger touch (touch=True) is skipped so one tap
    never counts twice.
    """
    if event.type == pygame.FINGERDOWN:
        surface = pygame.display.get_surface()
        width, height = surface.get_size() if surface else (0, 0)
        return event.x * width, event.y * height
    if (
        event.type == pygame.MOUSEBUTTONDOWN
        and getattr(event, "button", 1) == 1
        and not getattr(event, "touch", False)
    ):
        return event.pos
    return None
