"""The difficulty selection menu shown before each game."""

import pygame

from config.configs import MenuConfig
from config.data_structs import Colors, Difficulty


class DifficultyMenu:
    """Lets the player pick EASY, MID or HARD, which then starts the game.

    Desktop: A/D or the arrow keys move the highlight and SPACE/ENTER picks it,
    1-3 pick directly, or click a button. Mobile: tap a button. Text, layout
    and key bindings all come from the MenuConfig passed in.
    """

    def __init__(
        self,
        config: MenuConfig | None = None,
        default: Difficulty = Difficulty.MID,
    ) -> None:
        self.config = config or MenuConfig()
        self.options = tuple(Difficulty)
        self.selected_index = self.options.index(default)
        self.title_font = pygame.font.SysFont("arial", 52, bold=True)
        self.button_font = pygame.font.SysFont("arial", 40, bold=True)
        self.hint_font = pygame.font.SysFont("arial", 26)

    @property
    def selected(self) -> Difficulty:
        """The highlighted difficulty (the last one played, once a game ran)."""
        return self.options[self.selected_index]

    def button_rects(self, screen_size: tuple[int, int]) -> list[pygame.Rect]:
        """Screen rects of the buttons, left to right in option order."""
        layout = self.config.layout
        width, height = layout.button_size
        count = len(self.options)
        total = count * width + (count - 1) * layout.button_gap
        left = (screen_size[0] - total) // 2
        rects = []
        for i in range(count):
            rect = pygame.Rect(0, 0, width, height)
            rect.midleft = (left + i * (width + layout.button_gap), layout.buttons_y)
            rects.append(rect)
        return rects

    def handle_event(self, event: pygame.event.Event) -> Difficulty | None:
        """Update the highlight; return a difficulty once one is chosen."""
        if event.type == pygame.KEYDOWN:
            return self._handle_key(event.key)

        pos = self._press_position(event)
        if pos is None:
            return None
        surface = pygame.display.get_surface()
        size = surface.get_size() if surface else (0, 0)
        for index, rect in enumerate(self.button_rects(size)):
            if rect.collidepoint(pos):
                return self._choose(index)
        return None

    def draw(
        self,
        screen: pygame.Surface,
        *,
        is_mobile: bool,
        controls_hint: str | None = None,
    ) -> None:
        """Draw the title, buttons (highlight on the selected one) and hints."""
        text, layout = self.config.text, self.config.layout
        center_x = screen.get_width() // 2
        self._blit_centered(
            screen,
            self.title_font.render(text.title, True, Colors.WHITE),
            (center_x, layout.title_y),
        )

        for index, rect in enumerate(self.button_rects(screen.get_size())):
            chosen = index == self.selected_index
            if chosen:
                pygame.draw.rect(screen, layout.highlight_color, rect, border_radius=14)
            pygame.draw.rect(screen, Colors.WHITE, rect, width=4, border_radius=14)
            label = self.options[index].value.upper()
            text_color = Colors.BLACK if chosen else Colors.WHITE
            self._blit_centered(
                screen, self.button_font.render(label, True, text_color), rect.center
            )

        hint = text.mobile_hint if is_mobile else text.desktop_hint
        self._blit_centered(
            screen,
            self.hint_font.render(hint, True, Colors.WHITE),
            (center_x, layout.hint_y),
        )
        controls = controls_hint or (None if is_mobile else text.desktop_controls)
        if controls:
            self._blit_centered(
                screen,
                self.hint_font.render(controls, True, Colors.WHITE),
                (center_x, layout.controls_y),
            )

    def _handle_key(self, key: int) -> Difficulty | None:
        keys = self.config.keys
        if key in keys.previous:
            self.selected_index = max(0, self.selected_index - 1)
        elif key in keys.next:
            self.selected_index = min(len(self.options) - 1, self.selected_index + 1)
        elif key in keys.confirm:
            return self.selected
        elif key in keys.choose[: len(self.options)]:
            return self._choose(keys.choose.index(key))
        return None

    def _choose(self, index: int) -> Difficulty:
        self.selected_index = index
        return self.selected

    @staticmethod
    def _press_position(event: pygame.event.Event) -> tuple[float, float] | None:
        """Screen position of a finger press or real mouse click, else None.

        SDL's mouse copy of a finger touch (touch=True) is skipped so one tap
        never counts twice.
        """
        if event.type == pygame.FINGERDOWN:
            surface = pygame.display.get_surface()
            width, height = surface.get_size() if surface else (0, 0)
            return event.x * width, event.y * height
        if (
            event.type == pygame.MOUSEBUTTONDOWN
            and getattr(event, "button", 1) == 1
            and not getattr(event, "touch", False)
        ):
            return event.pos
        return None

    @staticmethod
    def _blit_centered(
        screen: pygame.Surface, surface: pygame.Surface, center: tuple[int, int]
    ) -> None:
        screen.blit(surface, surface.get_rect(center=center))
