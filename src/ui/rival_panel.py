"""The other player's progress during a race, and the race result after it."""

import pygame

from config.configs import RivalPanelConfig
from config.data_structs import PygameColorName
from network.lobby import LobbySnapshot, RivalProgress
from ui.text import draw_centered_text


class RivalStatusPanel:
    """Draws the rival's score and lives under this player's score, and the
    race result under GAME OVER once both players are out.
    """

    def __init__(self, config: RivalPanelConfig | None = None) -> None:
        self.config = config or RivalPanelConfig()
        self.status_font = pygame.font.SysFont("arial", self.config.status_font_size)
        self.result_font = pygame.font.SysFont(
            "arial", self.config.result_font_size, bold=True
        )

    def rival_status_line(self, rival: RivalProgress | None) -> str:
        """One line on how the rival is doing."""
        text = self.config.text
        if rival is None:
            return text.waiting
        if rival.finished:
            return text.finished.format(score=rival.score)
        if not rival.connected:
            return text.left
        return text.playing.format(score=rival.score, lives=rival.lives)

    def race_result_line(self, lobby: LobbySnapshot) -> str:
        """The race result, or a wait message while the rival is still playing."""
        text = self.config.result
        return (
            text.pending
            if lobby.outcome is None
            else text.headline_for_outcome(lobby.outcome)
        )

    def draw_rival_status(
        self, screen: pygame.Surface, rival: RivalProgress | None
    ) -> None:
        """Draw the rival line in the top-right corner, under the score."""
        surf = self.status_font.render(
            self.rival_status_line(rival), True, PygameColorName.WHITE
        )
        margin_x, top = self.config.status_topright
        screen.blit(surf, surf.get_rect(topright=(screen.get_width() - margin_x, top)))

    def draw_race_result(self, screen: pygame.Surface, lobby: LobbySnapshot) -> None:
        """Draw the race result under the GAME OVER title."""
        center = (
            screen.get_width() // 2,
            screen.get_height() // 2 + self.config.result_offset_y,
        )
        draw_centered_text(
            screen, self.race_result_line(lobby), self.result_font, center
        )
