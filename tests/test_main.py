"""Unit tests for setting up and running the game loop."""

import asyncio

import pygame
import pytest

import main
from config.data_structs import StateKeys
from network.page_bridge import OfflineTransport
from ui.start_screen import StartScreen


@pytest.mark.usefixtures("config")
def test_init_wires_the_two_player_match_to_the_lava():
    """The match reseeds the same generator the lava lanes draw from."""
    _, _, state, _, lanes, scene, match, _ = main.init()
    assert isinstance(scene.menu, StartScreen)
    assert isinstance(match.bridge.transport, OfflineTransport), "Desktop is offline"
    assert lanes[0].rng is match.lava_rng
    assert state["phase"] == "START"


@pytest.mark.usefixtures("config")
def test_main_loop_runs_until_quit(monkeypatch):
    """One pass of the loop syncs, handles events, updates and draws, then quits."""
    real_init = main.init
    seen = {}

    def init_then_quit():
        game = real_init()
        seen["state"] = game[2]
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        return game

    monkeypatch.setattr(main, "init", init_then_quit)
    asyncio.run(main.main())
    assert not seen["state"][StateKeys.RUNNING]
