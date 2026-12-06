"""Sending only what's new, and not too often."""

from typing import Any


class ThrottledChangeDetector:
    """Lets a value through when it differs from the last one let through,
    at most once per interval seconds (0: whenever it changes).
    """

    def __init__(self, interval: float = 0.0) -> None:
        self.interval = interval
        self._wait = 0.0
        self._last: Any = None

    def should_send(self, value: Any, dt: float = 0.0) -> bool:
        """Whether value should be sent now; dt is the time since the last call."""
        self._wait -= dt
        if self._wait > 0 or value == self._last:
            return False
        self._wait = self.interval
        self._last = value
        return True

    def forget_last_value(self) -> None:
        """Forget the last value, so the next one always passes."""
        self._wait = 0.0
        self._last = None
