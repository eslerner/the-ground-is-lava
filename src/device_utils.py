"""Helpers for detecting mobile/touch devices in browser and desktop builds."""

import sys
from typing import cast

import pygame


def _is_emscripten() -> bool:
    """Return True when running inside a browser WebAssembly/Emscripten runtime."""
    return cast(str, sys.platform) == "emscripten"


def _get_browser_windows() -> list[object]:
    """Return available browser window objects (parent first, then current)."""
    if not _is_emscripten():
        return []
    try:
        import platform  # pylint: disable=import-outside-toplevel

        win = getattr(platform, "window", None)
        if win is None:
            return []
        parent = getattr(win, "parent", None)
        windows: list[object] = []
        if parent is not None and parent is not win:
            windows.append(parent)
        windows.append(win)
        return windows
    except Exception:  # pylint: disable=broad-except
        return []


def _has_mobile_browser_signals() -> bool:
    """Check userAgent, maxTouchPoints, or narrow viewport on browser windows."""
    for win in _get_browser_windows():
        try:
            navigator = getattr(win, "navigator", None)
            ua = str(getattr(navigator, "userAgent", "")).lower()
            if any(
                token in ua
                for token in ("iphone", "android", "mobile", "ipod", "windows phone")
            ):
                return True

            max_touch = getattr(navigator, "maxTouchPoints", 0)
            if isinstance(max_touch, (int, float)) and max_touch > 0:
                inner_w = getattr(win, "innerWidth", None)
                if isinstance(inner_w, (int, float)) and inner_w <= 900:
                    return True
        except Exception:  # pylint: disable=broad-except
            continue
    return False


def is_phone_device(screen: pygame.Surface | None = None) -> bool:
    """Detect whether the game is running on a phone / touch-first mobile screen."""
    if _has_mobile_browser_signals():
        return True

    on_web = _is_emscripten()
    touch_devices = getattr(pygame, "get_num_touch_devices", lambda: 0)()
    if touch_devices > 0 and on_web:
        return True

    if on_web and screen is not None:
        width, height = screen.get_size()
        if min(width, height) <= 500 and height > width:
            return True

    return False
