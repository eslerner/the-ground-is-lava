"""Drawing text centred on a point: shared by the menus and HUD panels."""

import pygame

from config.data_structs import PygameColorName


def draw_centered_text(
    screen: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    center: tuple[int, int],
    *,
    alpha: int = 255,
) -> None:
    """Render white text at the given alpha and blit it centred on center."""
    surf = font.render(text, True, PygameColorName.WHITE)
    surf.set_alpha(alpha)
    screen.blit(surf, surf.get_rect(center=center))
