"""Talking to the web page around the game.

The game posts JSON messages to the page with postMessage and reads the
lobby snapshot the page leaves in sessionStorage. The transport is injected,
so the bridge works the same on desktop (offline), in pygbag, and in tests.
"""

import json
from typing import Any, Protocol

from config.data_structs import Difficulty, PageMessageType, PageStorageKey, PlayerMode
from controls.device_utils import browser_window
from entities.pose import PlayerPose
from network.lobby import Lobby


class PageTransport(Protocol):
    """How messages leave the game and how page data is read back."""

    def post(self, payload: str) -> None:
        """Send one JSON message to the page."""

    def read(self, key: str) -> str | None:
        """Read a value the page stored, or None if there is none."""


class OfflineTransport:
    """No page around the game (desktop): messages go nowhere."""

    def post(self, payload: str) -> None:
        """Drop the message: there is nobody to receive it."""
        del payload

    def read(self, key: str) -> str | None:
        """Nothing is ever stored."""
        del key


class BrowserTransport:
    """pygbag build: postMessage to the parent page, read its sessionStorage."""

    def __init__(self, window: Any) -> None:
        self.window = window

    def post(self, payload: str) -> None:
        """Post payload to the page that embeds the game."""
        self.window.parent.postMessage(payload, "*")

    def read(self, key: str) -> str | None:
        """Read key from sessionStorage, shared with the page (same site)."""
        value = self.window.sessionStorage.getItem(key)
        return value if isinstance(value, str) else None


def default_transport() -> PageTransport:
    """The browser transport inside pygbag, else the offline one."""
    window = browser_window()
    return OfflineTransport() if window is None else BrowserTransport(window)


class PageBridge:
    """Every message the game sends the page, encoded in one place."""

    def __init__(self, transport: PageTransport) -> None:
        self.transport = transport

    def read_lobby(self) -> Lobby:
        """The page's latest two-player lobby snapshot."""
        return Lobby.from_json(self.transport.read(PageStorageKey.LOBBY))

    def report_game_over(self, score: int, difficulty: Difficulty) -> None:
        """A game ended: the page keeps a high score for each difficulty."""
        self._send(PageMessageType.GAME_OVER, score=score, difficulty=difficulty.value)

    def choose_mode(self, mode: PlayerMode) -> None:
        """1 player leaves any lobby; 2 players makes one with a join code."""
        self._send(PageMessageType.PLAYER_MODE, players=mode.value)

    def ready_up(self, ready: bool, difficulty: Difficulty) -> None:
        """Ready up (or stop being ready) for the next race.

        Once both players are ready the race starts, at the host's difficulty.
        """
        self._send(PageMessageType.READY, ready=ready, difficulty=difficulty.value)

    def report_progress(self, score: int, lives: int) -> None:
        """Tell the other player how this race is going."""
        self._send(PageMessageType.PROGRESS, score=score, lives=lives)

    def report_pose(self, pose: PlayerPose) -> None:
        """Tell the other player where this player's runner is."""
        self._send(PageMessageType.POSE, pose=pose.to_dict())

    def join(self, code: str) -> None:
        """Join the game hosted under this join code."""
        self._send(PageMessageType.JOIN, code=code)

    def copy_invite(self) -> None:
        """Copy an invite link for this lobby to the clipboard."""
        self._send(PageMessageType.COPY_INVITE)

    def _send(self, kind: PageMessageType, **fields: Any) -> None:
        self.transport.post(json.dumps({"type": kind.value, **fields}))
