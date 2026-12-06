"""A pad for entering a friend's join code inside the game.

Phones have no keyboard for the game, so every character has a button; on a
computer the code can be typed as well.
"""

from dataclasses import replace

import pygame

from config.configs import JoinCodePadConfig
from controls.device_utils import current_screen_width, get_tap_or_left_click_position
from ui.button_row import CenteredButtonRow
from ui.text import draw_centered_text


class JoinCodePad:
    """Full-screen overlay: the code so far, a key for each character, a DEL
    key, and JOIN / CANCEL. JOIN only works once the code is complete.
    """

    def __init__(self, config: JoinCodePadConfig | None = None) -> None:
        self.config = config or JoinCodePadConfig()
        self.code = ""
        self.is_open = False
        layout = self.config.layout
        labels = [*self.config.code.alphabet, self.config.text.delete]
        per_row = layout.keys_per_row
        self.key_rows = [
            CenteredButtonRow(
                labels[start : start + per_row],
                replace(
                    layout.keys,
                    center_y=layout.keys.center_y + row * layout.row_step,
                ),
                selected_index=-1,
            )
            for row, start in enumerate(range(0, len(labels), per_row))
        ]
        text = self.config.text
        self.actions = CenteredButtonRow([text.join, text.cancel], layout.actions)
        self.title_font = pygame.font.SysFont("arial", 40, bold=True)
        self.code_font = pygame.font.SysFont("arial", 64, bold=True)

    @property
    def is_code_complete(self) -> bool:
        """Whether every character of the code has been entered."""
        return len(self.code) == self.config.code.length

    def open_with_empty_code(self) -> None:
        """Show the pad with an empty code."""
        self.code = ""
        self.is_open = True

    def hide(self) -> None:
        """Hide the pad."""
        self.is_open = False

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Enter, delete, cancel or submit; return the code once JOIN is chosen."""
        if event.type == pygame.KEYDOWN:
            return self._handle_typed_key(event)
        pos = get_tap_or_left_click_position(event)
        if pos is None:
            return None
        width = current_screen_width()
        for row in self.key_rows:
            index = row.button_index_at(pos, width)
            if index is not None:
                self._press_key(row.labels[index])
                return None
        action = self.actions.button_index_at(pos, width)
        if action == 0:
            return self._submit_code_if_complete()
        if action == 1:
            self.hide()
        return None

    def draw(self, screen: pygame.Surface) -> None:
        """Dim the screen, then draw the title, the code so far and the keys."""
        layout, text = self.config.layout, self.config.text
        overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, layout.overlay_alpha))
        screen.blit(overlay, (0, 0))

        center_x = screen.get_width() // 2
        draw_centered_text(
            screen, text.title, self.title_font, (center_x, layout.title_y)
        )
        slots = self.code.ljust(self.config.code.length, text.empty_slot)
        draw_centered_text(
            screen, " ".join(slots), self.code_font, (center_x, layout.code_y)
        )
        for row in self.key_rows:
            disabled = [
                i
                for i, label in enumerate(row.labels)
                if not self._is_key_usable(label)
            ]
            row.draw(screen, disabled=disabled)
        self.actions.draw(screen, disabled=() if self.is_code_complete else (0,))

    def _handle_typed_key(self, event: pygame.event.Event) -> str | None:
        keys = self.config.keys
        if event.key in keys.delete:
            self._press_key(self.config.text.delete)
        elif event.key in keys.submit:
            return self._submit_code_if_complete()
        elif event.key in keys.cancel:
            self.hide()
        else:
            char = getattr(event, "unicode", "").upper()
            if len(char) == 1 and char in self.config.code.alphabet:
                self._press_key(char)
        return None

    def _is_key_usable(self, label: str) -> bool:
        """DEL needs something to delete; characters need room left."""
        if label == self.config.text.delete:
            return bool(self.code)
        return not self.is_code_complete

    def _press_key(self, label: str) -> None:
        if not self._is_key_usable(label):
            return
        if label == self.config.text.delete:
            self.code = self.code[:-1]
        else:
            self.code += label

    def _submit_code_if_complete(self) -> str | None:
        if not self.is_code_complete:
            return None
        self.hide()
        return self.code
