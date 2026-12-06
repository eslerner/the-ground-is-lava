"""The two-player part of the start screen: lobby status and its buttons."""

import pygame

from config.configs import MenuConfig
from config.data_structs import InviteStatus, LobbyButton, LobbyPhase
from network.lobby import Lobby
from ui.button_row import ButtonRow
from ui.text import draw_centered_text


class LobbyPanel:
    """Shows the join code and who is in the lobby, over three buttons.

    READY UP is grey until both players are in and free; once pressed it
    reads READY! (press again to un-ready). JOIN A GAME is always there.
    COPY LINK only works for a host, once they have a join code.
    """

    def __init__(self, config: MenuConfig | None = None) -> None:
        self.config = config or MenuConfig()
        text = self.config.lobby_buttons
        self.buttons = ButtonRow(
            [text.ready_up, text.join, text.copy],
            self.config.layout.lobby_buttons,
            selected_index=-1,
        )
        self.status_font = pygame.font.SysFont("arial", 28, bold=True)

    def status_text(self, lobby: Lobby) -> str:
        """The line under the difficulties: join code and who we're waiting on."""
        text = self.config.lobby
        status = {
            LobbyPhase.UNAVAILABLE: text.unavailable,
            LobbyPhase.IDLE: text.connecting,
            LobbyPhase.CONNECTING: text.connecting,
            LobbyPhase.WAITING: text.waiting,
            LobbyPhase.READY: text.ready.nobody,
            LobbyPhase.YOU_READY: text.ready.you,
            LobbyPhase.RIVAL_READY: text.ready.rival,
            LobbyPhase.RACING: text.racing,
            LobbyPhase.ERROR: text.error,
        }[lobby.phase]
        if lobby.shared_code:
            return f"{text.join_code.format(code=lobby.shared_code)}  -  {status}"
        return status

    def disabled(self, lobby: Lobby) -> set[LobbyButton]:
        """Buttons that do nothing in this lobby."""
        off = set()
        if not lobby.can_ready_up:
            off.add(LobbyButton.READY)
        if lobby.shared_code is None:
            off.add(LobbyButton.COPY)
        return off

    def button_at(
        self, pos: tuple[float, float], screen_width: int, lobby: Lobby
    ) -> LobbyButton | None:
        """The working button under pos, if any."""
        index = self.buttons.index_at(pos, screen_width)
        if index is None or index in self.disabled(lobby):
            return None
        return LobbyButton(index)

    def copy_label(self, lobby: Lobby) -> str:
        """COPY LINK, or how the last copy went."""
        text = self.config.lobby_buttons
        return {
            InviteStatus.NONE: text.copy,
            InviteStatus.COPIED: text.copied,
            InviteStatus.FAILED: text.copy_failed,
        }[lobby.invite]

    def draw(self, screen: pygame.Surface, lobby: Lobby) -> None:
        """Draw the status line and the buttons (grey where they do nothing)."""
        center = (screen.get_width() // 2, self.config.layout.status_y)
        draw_centered_text(screen, self.status_text(lobby), self.status_font, center)
        text = self.config.lobby_buttons
        ready_label = text.ready if lobby.me_ready else text.ready_up
        self.buttons.labels = (ready_label, text.join, self.copy_label(lobby))
        self.buttons.selected_index = LobbyButton.READY if lobby.me_ready else -1
        self.buttons.draw(screen, disabled=self.disabled(lobby))
