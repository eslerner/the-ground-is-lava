"""The start screen: 1 or 2 players, a difficulty, and (for 2) the lobby."""

from dataclasses import dataclass

import pygame

from config.configs import MenuConfig
from config.data_structs import Difficulty, LobbyButton, LobbyRole, PlayerMode
from controls.device_utils import press_position, screen_width
from network.lobby import Lobby
from network.match import TwoPlayerMatch
from ui.button_row import ButtonRow
from ui.difficulty_menu import DifficultyMenu
from ui.join_pad import JoinPad
from ui.lobby_panel import LobbyPanel


@dataclass(frozen=True)
class StartGame:
    """The player picked a difficulty for a 1 player game: start it now."""

    difficulty: Difficulty


@dataclass(frozen=True)
class ReadyUp:
    """The player readied up for the next race (or stopped being ready)."""

    ready: bool
    difficulty: Difficulty

    def send(self, match: TwoPlayerMatch) -> None:
        """Tell the lobby; the race starts once both players are ready."""
        match.ready_up(self.ready, self.difficulty)


@dataclass(frozen=True)
class ChangeMode:
    """The player switched between 1 and 2 players."""

    mode: PlayerMode

    def send(self, match: TwoPlayerMatch) -> None:
        """Open a lobby (2 players) or leave it (1 player)."""
        match.choose_mode(self.mode)


@dataclass(frozen=True)
class JoinGame:
    """The player entered a friend's join code."""

    code: str

    def send(self, match: TwoPlayerMatch) -> None:
        """Join the friend's lobby."""
        match.join(self.code)


@dataclass(frozen=True)
class CopyInvite:
    """The host asked for an invite link to share."""

    def send(self, match: TwoPlayerMatch) -> None:
        """Have the page copy the invite link."""
        match.copy_invite()


class StartScreen:
    """Menu shown before each game.

    1 player: choosing a difficulty starts the game, as it always has.
    2 players: choosing a difficulty only selects it. READY UP (or SPACE/ENTER)
    readies up once both players are in the lobby, and pressing it again
    un-readies. When both players are ready the race starts, at the host's
    difficulty.
    JOIN A GAME (or J) opens a pad to enter a friend's code; COPY LINK copies
    an invite link. TAB, or the toggle at the top, switches 1 and 2 players.
    """

    def __init__(self, config: MenuConfig | None = None) -> None:
        self.config = config or MenuConfig()
        self.modes = tuple(PlayerMode)
        self.mode_toggle = ButtonRow(
            self.config.text.mode_labels, self.config.layout.modes
        )
        self.difficulty_menu = DifficultyMenu(self.config)
        self.lobby_panel = LobbyPanel(self.config)
        self.join_pad = JoinPad(self.config.join_pad)
        self.lobby = Lobby()

    @property
    def mode(self) -> PlayerMode:
        """1 or 2 players, as the toggle shows."""
        return self.modes[self.mode_toggle.selected_index]

    @property
    def selected(self) -> Difficulty:
        """The highlighted difficulty."""
        return self.difficulty_menu.selected

    @property
    def typing(self) -> bool:
        """Whether keys are going into the join-code pad (ESC cancels it)."""
        return self.join_pad.is_open

    def sync(self, lobby: Lobby) -> None:
        """Take the page's latest lobby; joining someone's game means 2 players."""
        joined = (
            lobby.role is LobbyRole.GUEST and self.lobby.role is not LobbyRole.GUEST
        )
        self.lobby = lobby
        if joined:
            self._set_mode(PlayerMode.DUO)
            self.join_pad.close()

    def handle_event(
        self, event: pygame.event.Event
    ) -> StartGame | ChangeMode | ReadyUp | JoinGame | CopyInvite | None:
        """Route one event; return what the player asked for, if anything."""
        if self.join_pad.is_open:
            code = self.join_pad.handle_event(event)
            return None if code is None else JoinGame(code)
        key = event.key if event.type == pygame.KEYDOWN else None
        pos = press_position(event)
        mode_index = (
            None if pos is None else self.mode_toggle.index_at(pos, screen_width())
        )
        if key in self.config.keys.toggle_mode:
            return self._set_mode(self.modes[1 - self.mode_toggle.selected_index])
        if mode_index is not None:
            return self._set_mode(self.modes[mode_index])
        if self.mode is PlayerMode.SOLO:
            return self._handle_solo(event)
        return self._handle_duo(event, key, pos)

    def _handle_solo(self, event: pygame.event.Event) -> StartGame | None:
        """1 player: picking a difficulty starts the game."""
        chosen = self.difficulty_menu.handle_event(event)
        return None if chosen is None else StartGame(chosen)

    def _handle_duo(
        self,
        event: pygame.event.Event,
        key: int | None,
        pos: tuple[float, float] | None,
    ) -> ReadyUp | CopyInvite | None:
        """2 players: difficulties only select; the lobby buttons act."""
        keys = self.config.keys
        button = (
            None
            if pos is None
            else self.lobby_panel.button_at(pos, screen_width(), self.lobby)
        )
        lobby = self.lobby
        if button is LobbyButton.READY or (key in keys.confirm and lobby.can_ready_up):
            return ReadyUp(not lobby.me_ready, self.selected)
        if button is LobbyButton.COPY:
            return CopyInvite()
        if button is LobbyButton.JOIN or key in keys.join:
            self.join_pad.open()
        elif key not in keys.confirm:
            self.difficulty_menu.handle_event(event)
        return None

    def draw(
        self,
        screen: pygame.Surface,
        *,
        is_mobile: bool,
        controls_hint: str | None = None,
    ) -> None:
        """Draw the mode toggle, the difficulties, then hints or the lobby.

        The join-code pad, when open, covers everything.
        """
        self.mode_toggle.draw(screen)
        solo = self.mode is PlayerMode.SOLO
        self.difficulty_menu.draw(
            screen, is_mobile=is_mobile, controls_hint=controls_hint, hints=solo
        )
        if not solo:
            self.lobby_panel.draw(screen, self.lobby)
        if self.join_pad.is_open:
            self.join_pad.draw(screen)

    def _set_mode(self, mode: PlayerMode) -> ChangeMode | None:
        if mode is self.mode:
            return None
        self.mode_toggle.selected_index = self.modes.index(mode)
        return ChangeMode(mode)
