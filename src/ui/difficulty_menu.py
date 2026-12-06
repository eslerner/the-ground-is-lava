"""The difficulty selection menu shown before each game."""

import pygame

from config.configs import StartMenuConfig
from config.data_structs import Difficulty
from controls.device_utils import current_screen_width, get_tap_or_left_click_position
from ui.button_row import CenteredButtonRow
from ui.text import draw_centered_text


class DifficultyMenu:
    """Lets the player pick EASY, MID or HARD.

    Desktop: A/D or the arrow keys move the highlight and SPACE/ENTER picks it,
    1-3 pick directly, or click a button. Mobile: tap a button. Text, layout
    and key bindings all come from the StartMenuConfig passed in.
    """

    def __init__(
        self,
        config: StartMenuConfig | None = None,
        default: Difficulty = Difficulty.MID,
    ) -> None:
        self.config = config or StartMenuConfig()
        self.options = tuple(Difficulty)
        self.buttons = CenteredButtonRow(
            [option.value.upper() for option in self.options],
            self.config.layout.difficulties,
            selected_index=self.options.index(default),
        )
        self.title_font = pygame.font.SysFont("arial", 52, bold=True)
        self.hint_font = pygame.font.SysFont("arial", 26)

    @property
    def selected_index(self) -> int:
        """Position of the highlighted difficulty in options."""
        return self.buttons.selected_index

    @selected_index.setter
    def selected_index(self, index: int) -> None:
        self.buttons.selected_index = index

    @property
    def selected_difficulty(self) -> Difficulty:
        """The highlighted difficulty (the last one played, once a game ran)."""
        return self.options[self.selected_index]

    def handle_event(self, event: pygame.event.Event) -> Difficulty | None:
        """Update the highlight; return a difficulty once one is chosen."""
        if event.type == pygame.KEYDOWN:
            return self._handle_menu_key(event.key)

        pos = get_tap_or_left_click_position(event)
        index = (
            None
            if pos is None
            else self.buttons.button_index_at(pos, current_screen_width())
        )
        return None if index is None else self._select_and_return_difficulty(index)

    def draw(
        self,
        screen: pygame.Surface,
        *,
        is_mobile: bool,
        controls_hint: str | None = None,
        hints: bool = True,
    ) -> None:
        """Draw the title and buttons, and (unless hints=False) the hint lines."""
        text, layout = self.config.text, self.config.layout
        center_x = screen.get_width() // 2
        draw_centered_text(
            screen, text.title, self.title_font, (center_x, layout.title_y)
        )
        self.buttons.draw(screen)
        if not hints:
            return

        hint = text.mobile_hint if is_mobile else text.desktop_hint
        draw_centered_text(screen, hint, self.hint_font, (center_x, layout.hint_y))
        controls = controls_hint or (None if is_mobile else text.desktop_controls)
        if controls:
            draw_centered_text(
                screen, controls, self.hint_font, (center_x, layout.controls_y)
            )

    def _handle_menu_key(self, key: int) -> Difficulty | None:
        keys = self.config.keys
        if key in keys.previous:
            self.selected_index = max(0, self.selected_index - 1)
        elif key in keys.next:
            self.selected_index = min(len(self.options) - 1, self.selected_index + 1)
        elif key in keys.confirm:
            return self.selected_difficulty
        elif key in keys.choose[: len(self.options)]:
            return self._select_and_return_difficulty(keys.choose.index(key))
        return None

    def _select_and_return_difficulty(self, index: int) -> Difficulty:
        self.selected_index = index
        return self.selected_difficulty
