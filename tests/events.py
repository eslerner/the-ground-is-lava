"""Pygame input events for tests: key presses, clicks and finger taps."""

import pygame


def key(code: int) -> pygame.event.Event:
    """A key being pressed."""
    return pygame.event.Event(pygame.KEYDOWN, key=code)


def typed(char: str) -> pygame.event.Event:
    """A key that types char (letters and digits)."""
    return pygame.event.Event(
        pygame.KEYDOWN, key=pygame.key.key_code(char.lower()), unicode=char
    )


def click(pos, *, button: int = 1, touch: bool = False) -> pygame.event.Event:
    """A mouse click at pos (touch=True: SDL's mouse copy of a finger tap)."""
    return pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, button=button, pos=pos, touch=touch
    )


def tap(pos) -> pygame.event.Event:
    """A finger landing at pos on the current screen."""
    width, height = pygame.display.get_surface().get_size()
    return pygame.event.Event(
        pygame.FINGERDOWN, x=pos[0] / width, y=pos[1] / height, finger_id=0
    )
