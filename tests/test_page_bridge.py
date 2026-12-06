"""Unit tests for the messages between the game and its web page."""

import sys
from types import SimpleNamespace

import pytest

from config.data_structs import Difficulty, LobbyPhase, PlayerCountMode
from entities.pose import PlayerPose
from network.lobby import LobbySnapshot
from network.page_bridge import (
    NoWebPageTransport,
    PygbagBrowserTransport,
    WebPageMessenger,
    create_web_page_transport,
)


def _fake_window(stored=None) -> SimpleNamespace:
    """The bits of a browser window the browser transport uses.

    Messages posted to the parent page collect in the window's posted list.
    """
    posted: list[tuple[str, str]] = []
    return SimpleNamespace(
        posted=posted,
        parent=SimpleNamespace(
            postMessage=lambda payload, origin: posted.append((payload, origin))
        ),
        sessionStorage=SimpleNamespace(getItem=lambda key: stored),
    )


def test_offline_transport_sends_nothing_and_reads_nothing():
    """On desktop there is no page: posts vanish and reads find nothing."""
    transport = NoWebPageTransport()
    transport.post_json_message('{"type": "PROGRESS"}')
    assert transport.read_session_storage("anything") is None


def test_browser_transport_posts_to_the_parent_page():
    """Messages go to the page that embeds the game."""
    window = _fake_window()
    PygbagBrowserTransport(window).post_json_message("hello")
    assert window.posted == [("hello", "*")]


@pytest.mark.parametrize(
    ("stored", "expected"), [("{}", "{}"), (None, None), (3, None)]
)
def test_browser_transport_reads_session_storage(stored, expected):
    """Only strings count as stored values (JS null arrives as None)."""
    assert (
        PygbagBrowserTransport(_fake_window(stored)).read_session_storage("key")
        == expected
    )


def test_default_transport_is_offline_on_desktop():
    """Tests run on desktop, where there is no browser window."""
    assert isinstance(create_web_page_transport(), NoWebPageTransport)


def test_default_transport_uses_the_pygbag_window(monkeypatch):
    """Inside pygbag the browser window from its platform module is used."""
    window = _fake_window()
    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setitem(sys.modules, "platform", SimpleNamespace(window=window))
    transport = create_web_page_transport()
    assert isinstance(transport, PygbagBrowserTransport)
    assert transport.window is window


def test_messenger_encodes_every_message(page):
    """Each report becomes one JSON message with a type and its fields."""
    bridge = WebPageMessenger(page)
    bridge.report_game_over(17, Difficulty.HARD)
    bridge.send_player_count_mode(PlayerCountMode.DUO)
    bridge.ready_up(False, Difficulty.EASY)
    bridge.report_progress(5, 2)
    bridge.report_pose(PlayerPose(x=10.0, z=2.5, frame=1))
    bridge.join_with_code("ABC234")
    bridge.copy_invite()
    assert page.posted == [
        {"type": "GAME_OVER", "score": 17, "difficulty": "hard"},
        {"type": "PLAYER_MODE", "players": 2},
        {"type": "READY", "ready": False, "difficulty": "easy"},
        {"type": "PROGRESS", "score": 5, "lives": 2},
        {
            "type": "POSE",
            "pose": {
                "x": 10.0,
                "z": 2.5,
                "crouching": False,
                "facing_right": True,
                "frame": 1,
                "visible": True,
            },
        },
        {"type": "JOIN", "code": "ABC234"},
        {"type": "COPY_INVITE"},
    ]


def test_messenger_reads_the_lobby_the_page_stored(page):
    """The lobby comes from the page's snapshot."""
    bridge = WebPageMessenger(page)
    assert bridge.read_lobby() == LobbySnapshot.unavailable_without_web_page()
    page.set_lobby(status="waiting", role="host", code="ABC234")
    assert bridge.read_lobby().phase is LobbyPhase.WAITING
    assert bridge.read_lobby().code == "ABC234"
