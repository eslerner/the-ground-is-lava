"""Helpers for detecting mobile/touch devices in browser and desktop builds."""

import sys
from typing import Any, cast

import pygame

MOBILE_UA_TOKENS = ("iphone", "ipad", "ipod", "android", "mobile", "windows phone")


def _is_emscripten() -> bool:
    """Return True when running inside a browser WebAssembly/Emscripten runtime."""
    return cast(str, sys.platform) == "emscripten"


def _get_browser_window() -> Any:
    """Return the pygbag browser window object, or None outside the browser."""
    if not _is_emscripten():
        return None
    try:
        import platform  # pylint: disable=import-outside-toplevel

        return getattr(platform, "window", None)
    except Exception:  # pylint: disable=broad-except
        return None


def _to_number(value: Any) -> float:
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
    if any(token in ua for token in MOBILE_UA_TOKENS):
        return True
    return "macintosh" in ua and max_touch_points > 1


def _has_coarse_pointer(window: Any) -> bool:
    """Return True if the browser's primary pointer is a finger (touch-first)."""
    try:
        return bool(window.matchMedia("(pointer: coarse)").matches)
    except Exception:  # pylint: disable=broad-except
        return False


def is_phone_device(window: Any = None) -> bool:
    """Detect whether the game is running in a phone / tablet browser.

    Desktop (non-browser) builds are never treated as mobile. Pass ``window`` to
    check a specific browser window object; by default the pygbag one is used.
    """
    if window is None:
        window = _get_browser_window()
    if window is None:
        return False

    try:
        navigator = getattr(window, "navigator", None)
        user_agent = str(getattr(navigator, "userAgent", "") or "")
        max_touch = _to_number(getattr(navigator, "maxTouchPoints", 0))
    except Exception:  # pylint: disable=broad-except
        return False

    if is_mobile_user_agent(user_agent, max_touch):
        return True
    # A touch-capable device whose primary pointer is a finger, not a mouse.
    # (Touchscreen laptops report touch points but a "fine" mouse pointer.)
    return max_touch > 0 and _has_coarse_pointer(window)


def is_touch_event(event: pygame.event.Event) -> bool:
    """Return True for a finger touching the screen."""
    return event.type == pygame.FINGERDOWN


def is_tap_event(event: pygame.event.Event, *, is_mobile: bool) -> bool:
    """Return True if the event is a single tap on a mobile device.

    SDL may report one tap as both FINGERDOWN and a synthetic mouse click
    (flagged with ``touch=True``); the synthetic click is ignored so one tap
    never counts twice. Real mouse clicks only count as taps in mobile mode.
    """
    if is_touch_event(event):
        return True
    return (
        is_mobile
        and event.type == pygame.MOUSEBUTTONDOWN
        and not getattr(event, "touch", False)
    )
