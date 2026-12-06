"""Unit tests for the lobby status line and READY UP button."""

import pygame
import pytest

from config.configs import LobbyStatusText
from config.data_structs import InviteLinkCopyStatus, LobbyButton, LobbyPhase, LobbyRole
from network.lobby import LobbySnapshot
from ui.lobby_panel import LobbyPanel

TEXT = LobbyStatusText()


@pytest.fixture(name="panel")
def fixture_panel(config) -> LobbyPanel:
    """A lobby panel with the default text."""
    del config  # only needed to start pygame
    return LobbyPanel()


@pytest.mark.parametrize(
    ("phase", "expected"),
    [
        (LobbyPhase.UNAVAILABLE, TEXT.unavailable),
        (LobbyPhase.IDLE, TEXT.connecting),
        (LobbyPhase.CONNECTING, TEXT.connecting),
        (LobbyPhase.WAITING, TEXT.waiting),
        (LobbyPhase.READY, TEXT.ready.nobody),
        (LobbyPhase.YOU_READY, TEXT.ready.you),
        (LobbyPhase.RIVAL_READY, TEXT.ready.rival),
        (LobbyPhase.RACING, TEXT.racing),
        (LobbyPhase.ERROR, TEXT.error),
    ],
)
def test_status_line_for_each_phase(panel, phase, expected):
    """Every lobby phase has its own message."""
    assert panel.status_line(LobbySnapshot(phase=phase)) == expected


def test_host_sees_the_join_code_and_the_wait(panel):
    """The host gets the code to share alongside the waiting message."""
    lobby = LobbySnapshot(role=LobbyRole.HOST, phase=LobbyPhase.WAITING, code="ABC234")
    assert panel.status_line(lobby) == (
        "JOIN CODE: ABC234  -  Waiting for the other player"
    )


def test_guest_never_shows_a_join_code(panel):
    """Only the host shares a code; a joined guest just sees the status."""
    lobby = LobbySnapshot(role=LobbyRole.GUEST, phase=LobbyPhase.READY, code="ABC234")
    assert panel.status_line(lobby) == TEXT.ready.nobody


def test_buttons_follow_the_lobby(panel):
    """READY UP needs both players; COPY LINK needs a code to share."""
    assert panel.disabled_buttons(LobbySnapshot(phase=LobbyPhase.WAITING)) == {
        LobbyButton.READY,
        LobbyButton.COPY,
    }
    host = LobbySnapshot(role=LobbyRole.HOST, phase=LobbyPhase.READY, code="ABC234")
    assert panel.disabled_buttons(host) == set()


def test_button_at_finds_only_working_buttons(panel):
    """A press on a disabled button, or on no button, is nothing."""
    rects = panel.buttons.button_rects(1280)
    waiting = LobbySnapshot(phase=LobbyPhase.WAITING)
    assert panel.enabled_button_at(rects[0].center, 1280, waiting) is None
    assert panel.enabled_button_at(rects[1].center, 1280, waiting) is LobbyButton.JOIN
    assert panel.enabled_button_at((5, 5), 1280, waiting) is None
    ready = LobbySnapshot(role=LobbyRole.HOST, phase=LobbyPhase.READY, code="ABC234")
    assert panel.enabled_button_at(rects[0].center, 1280, ready) is LobbyButton.READY
    assert panel.enabled_button_at(rects[2].center, 1280, ready) is LobbyButton.COPY


@pytest.mark.parametrize(
    ("invite", "label"),
    [
        (InviteLinkCopyStatus.NONE, "COPY LINK"),
        (InviteLinkCopyStatus.COPIED, "LINK COPIED!"),
        (InviteLinkCopyStatus.FAILED, "COPY FAILED"),
    ],
)
def test_copy_button_reports_how_copying_went(panel, invite, label):
    """The COPY LINK button turns into the copy's result."""
    assert panel.copy_link_label(LobbySnapshot(invite=invite)) == label


@pytest.mark.parametrize(
    ("phase", "label", "lit"),
    [
        (LobbyPhase.READY, "READY UP", False),
        (LobbyPhase.RIVAL_READY, "READY UP", False),
        (LobbyPhase.YOU_READY, "READY!", True),
    ],
)
def test_ready_button_shows_whether_you_are_ready(panel, phase, label, lit):
    """Readying up turns the button into a lit READY! (press again to undo)."""
    screen = pygame.display.get_surface()
    panel.draw(screen, LobbySnapshot(phase=phase))
    assert panel.buttons.labels[LobbyButton.READY] == label
    assert (panel.buttons.selected_index == LobbyButton.READY) == lit
