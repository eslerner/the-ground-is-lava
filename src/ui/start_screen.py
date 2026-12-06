"""The start screen: 1 or 2 players, a difficulty, and (for 2) the lobby."""

from dataclasses import dataclass

import pygame

from config.configs import StartMenuConfig
from config.data_structs import Difficulty, LobbyButton, LobbyRole, PlayerCountMode
from controls.device_utils import current_screen_width, get_tap_or_left_click_position
from network.lobby import LobbySnapshot
from network.match import TwoPlayerMatch
from ui.button_row import CenteredButtonRow
from ui.difficulty_menu import DifficultyMenu
from ui.join_pad import JoinCodePad
from ui.lobby_panel import LobbyPanel


@dataclass(frozen=True)
class StartSoloGameAction:
    """The player picked a difficulty for a 1 player game: start it now."""

    difficulty: Difficulty


@dataclass(frozen=True)
class ToggleReadyAction:
    """The player readied up for the next race (or stopped being ready)."""

    ready: bool
    difficulty: Difficulty

    def send_to_lobby(self, match: TwoPlayerMatch) -> None:
        """Tell the lobby; the race starts once both players are ready."""
        match.ready_up(self.ready, self.difficulty)


@dataclass(frozen=True)
class ChangePlayerCountAction:
    """The player switched between 1 and 2 players."""

    mode: PlayerCountMode

    def send_to_lobby(self, match: TwoPlayerMatch) -> None:
        """Open a lobby (2 players) or leave it (1 player)."""
        match.send_player_count_mode(self.mode)


@dataclass(frozen=True)
class JoinFriendsGameAction:
    """The player entered a friend's join code."""

    code: str

    def send_to_lobby(self, match: TwoPlayerMatch) -> None:
        """Join the friend's lobby."""
        match.join_with_code(self.code)


@dataclass(frozen=True)
class CopyInviteLinkAction:
    """The host asked for an invite link to share."""

    def send_to_lobby(self, match: TwoPlayerMatch) -> None:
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

    def __init__(self, config: StartMenuConfig | None = None) -> None:
        self.config = config or StartMenuConfig()
        self.modes = tuple(PlayerCountMode)
        self.mode_toggle = CenteredButtonRow(
            self.config.text.mode_labels, self.config.layout.modes
        )
        self.difficulty_menu = DifficultyMenu(self.config)
        self.lobby_panel = LobbyPanel(self.config)
        self.join_pad = JoinCodePad(self.config.join_pad)
        self.lobby = LobbySnapshot()

    @property
    def player_count_mode(self) -> PlayerCountMode:
        """1 or 2 players, as the toggle shows."""
        return self.modes[self.mode_toggle.selected_index]

    @property
    def selected_difficulty(self) -> Difficulty:
        """The highlighted difficulty."""
        return self.difficulty_menu.selected_difficulty

    @property
    def is_join_pad_open(self) -> bool:
        """Whether keys are going into the join-code pad (ESC cancels it)."""
        return self.join_pad.is_open

    def sync_with_lobby(self, lobby: LobbySnapshot) -> None:
        """Take the page's latest lobby; joining someone's game means 2 players."""
        joined = (
            lobby.role is LobbyRole.GUEST and self.lobby.role is not LobbyRole.GUEST
        )
        self.lobby = lobby
        if joined:
            self._switch_player_count_mode(PlayerCountMode.DUO)
            self.join_pad.hide()

    def handle_event(
        self, event: pygame.event.Event
    ) -> (
        StartSoloGameAction
        | ChangePlayerCountAction
        | ToggleReadyAction
        | JoinFriendsGameAction
        | CopyInviteLinkAction
        | None
    ):
        """Route one event; return what the player asked for, if anything."""
        if self.join_pad.is_open:
            code = self.join_pad.handle_event(event)
            return None if code is None else JoinFriendsGameAction(code)
        key = event.key if event.type == pygame.KEYDOWN else None
        pos = get_tap_or_left_click_position(event)
        mode_index = (
            None
            if pos is None
            else self.mode_toggle.button_index_at(pos, current_screen_width())
        )
        if key in self.config.keys.toggle_mode:
            return self._switch_player_count_mode(
                self.modes[1 - self.mode_toggle.selected_index]
            )
        if mode_index is not None:
            return self._switch_player_count_mode(self.modes[mode_index])
        if self.player_count_mode is PlayerCountMode.SOLO:
            return self._handle_one_player_menu_event(event)
        return self._handle_two_player_menu_event(event, key, pos)

    def _handle_one_player_menu_event(
        self, event: pygame.event.Event
    ) -> StartSoloGameAction | None:
        """1 player: picking a difficulty starts the game."""
        chosen = self.difficulty_menu.handle_event(event)
        return None if chosen is None else StartSoloGameAction(chosen)

    def _handle_two_player_menu_event(
        self,
        event: pygame.event.Event,
        key: int | None,
        pos: tuple[float, float] | None,
    ) -> ToggleReadyAction | CopyInviteLinkAction | None:
        """2 players: difficulties only select; the lobby buttons act."""
        keys = self.config.keys
        button = (
            None
            if pos is None
            else self.lobby_panel.enabled_button_at(
                pos, current_screen_width(), self.lobby
            )
        )
        lobby = self.lobby
        if button is LobbyButton.READY or (key in keys.confirm and lobby.can_ready_up):
            return ToggleReadyAction(
                not lobby.is_this_player_ready, self.selected_difficulty
            )
        if button is LobbyButton.COPY:
            return CopyInviteLinkAction()
        if button is LobbyButton.JOIN or key in keys.join:
            self.join_pad.open_with_empty_code()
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
        solo = self.player_count_mode is PlayerCountMode.SOLO
        self.difficulty_menu.draw(
            screen, is_mobile=is_mobile, controls_hint=controls_hint, hints=solo
        )
        if not solo:
            self.lobby_panel.draw(screen, self.lobby)
        if self.join_pad.is_open:
            self.join_pad.draw(screen)

    def _switch_player_count_mode(
        self, mode: PlayerCountMode
    ) -> ChangePlayerCountAction | None:
        if mode is self.player_count_mode:
            return None
        self.mode_toggle.selected_index = self.modes.index(mode)
        return ChangePlayerCountAction(mode)
