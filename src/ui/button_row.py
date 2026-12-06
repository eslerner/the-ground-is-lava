"""A centred row of outlined buttons with at most one highlighted choice."""

from collections.abc import Collection, Sequence

import pygame

from config.configs import ButtonRowStyle
from config.data_structs import PygameColorName


class CenteredButtonRow:
    """Buttons laid out left to right, centred on the screen.

    The button at selected_index is filled with the highlight colour (use -1
    for none). Used for every button the game draws: difficulties, the 1/2
    player toggle, the lobby buttons and the join-code pad.
    """

    def __init__(
        self, labels: Sequence[str], style: ButtonRowStyle, selected_index: int = 0
    ) -> None:
        self.labels = tuple(labels)
        self.style = style
        self.selected_index = selected_index
        self.font = pygame.font.SysFont("arial", style.font_size, bold=True)

    def button_rects(self, screen_width: int) -> list[pygame.Rect]:
        """Screen rects of the buttons, left to right in label order."""
        width, height = self.style.button_size
        count = len(self.labels)
        total = count * width + (count - 1) * self.style.gap
        left = (screen_width - total) // 2
        rects = []
        for i in range(count):
            rect = pygame.Rect(0, 0, width, height)
            rect.midleft = (left + i * (width + self.style.gap), self.style.center_y)
            rects.append(rect)
        return rects

    def button_index_at(
        self, pos: tuple[float, float], screen_width: int
    ) -> int | None:
        """Index of the button under pos, or None if pos misses them all."""
        for index, rect in enumerate(self.button_rects(screen_width)):
            if rect.collidepoint(pos):
                return index
        return None

    def draw(self, screen: pygame.Surface, *, disabled: Collection[int] = ()) -> None:
        """Draw every button; disabled ones are grey and never highlighted."""
        style = self.style
        for index, rect in enumerate(self.button_rects(screen.get_width())):
            outline = (
                PygameColorName.GREY if index in disabled else PygameColorName.WHITE
            )
            chosen = index == self.selected_index and index not in disabled
            if chosen:
                pygame.draw.rect(
                    screen,
                    style.highlight_color,
                    rect,
                    border_radius=style.border_radius,
                )
            pygame.draw.rect(
                screen,
                outline,
                rect,
                width=style.border_width,
                border_radius=style.border_radius,
            )
            label = self.font.render(
                self.labels[index], True, PygameColorName.BLACK if chosen else outline
            )
            screen.blit(label, label.get_rect(center=rect.center))
