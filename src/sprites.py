"""Module to contain logic specifically for sprites."""

from dataclasses import dataclass
from pathlib import Path

import pygame


@dataclass
class PlayerSprites:
    """Holds pre-scaled and pre-flipped surfaces for the player."""

    walk_right: list[pygame.Surface]
    walk_left: list[pygame.Surface]
    crouch_right: pygame.Surface
    crouch_left: pygame.Surface

    @classmethod
    def load(cls, target_size: tuple[int, int]) -> "PlayerSprites":
        """Load walk cycle and crouch images from assets/images and pre-flip them."""
        current_dir = Path(__file__).resolve().parent
        img_dir = current_dir / "assets" / "images"

        walk_right: list[pygame.Surface] = []
        walk_left: list[pygame.Surface] = []

        for i in range(1, 9):
            raw_img = pygame.image.load(img_dir / f"w_r_{i}.png").convert_alpha()
            scaled = pygame.transform.smoothscale(raw_img, target_size)
            walk_right.append(scaled)
            walk_left.append(pygame.transform.flip(scaled, True, False))

        raw_crouch = pygame.image.load(img_dir / "crouched.png").convert_alpha()
        raw_crouch = raw_crouch.subsurface(raw_crouch.get_bounding_rect())
        crouch_size = (target_size[0], int(target_size[1] * 0.8))
        crouch_right = pygame.transform.smoothscale(raw_crouch, crouch_size)
        crouch_left = pygame.transform.flip(crouch_right, True, False)

        return cls(
            walk_right=walk_right,
            walk_left=walk_left,
            crouch_right=crouch_right,
            crouch_left=crouch_left,
        )


@dataclass
class LavaSprites:
    """Holds pre-scaled animation frames for the lava hazard."""

    frames: list[pygame.Surface]

    @classmethod
    def load(cls, target_size: tuple[int, int]) -> "LavaSprites":
        """Load lava_1..lava_8 from assets/images, scaled with crisp pixel edges."""
        img_dir = Path(__file__).resolve().parent / "assets" / "images"
        frames = [
            pygame.transform.scale(
                pygame.image.load(img_dir / f"lava_{i}.png").convert_alpha(),
                target_size,
            )
            for i in range(1, 9)
        ]
        return cls(frames=frames)
