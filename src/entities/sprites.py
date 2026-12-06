"""Module to contain logic specifically for sprites."""

import math
from dataclasses import dataclass
from pathlib import Path

import pygame


@dataclass
class PlayerSpriteFrames:
    """Holds pre-scaled and pre-flipped surfaces for the player.

    crouch_right/crouch_left hold the still crouch at index 0, followed by the
    crouch-walk cycle.
    """

    walk_right: list[pygame.Surface]
    walk_left: list[pygame.Surface]
    crouch_right: list[pygame.Surface]
    crouch_left: list[pygame.Surface]

    @classmethod
    def load_scaled_frames(
        cls, target_size: tuple[int, int], crouch_height: int
    ) -> "PlayerSpriteFrames":
        """Load walk cycle and crouch images from assets/images and pre-flip them."""
        src_dir = Path(__file__).resolve().parent.parent
        img_dir = src_dir / "assets" / "images"

        walk_right: list[pygame.Surface] = []
        walk_left: list[pygame.Surface] = []

        for i in range(1, 9):
            raw_img = pygame.image.load(img_dir / f"w_r_{i}.png").convert_alpha()
            scaled = pygame.transform.smoothscale(raw_img, target_size)
            walk_right.append(scaled)
            walk_left.append(pygame.transform.flip(scaled, True, False))

        crouch_right = cls._load_crouch_frames_facing_right(
            img_dir, (target_size[0], crouch_height)
        )
        crouch_left = [pygame.transform.flip(f, True, False) for f in crouch_right]

        return cls(
            walk_right=walk_right,
            walk_left=walk_left,
            crouch_right=crouch_right,
            crouch_left=crouch_left,
        )

    @staticmethod
    def _load_crouch_frames_facing_right(
        img_dir: Path, crouch_size: tuple[int, int], walk_frames: int = 6
    ) -> list[pygame.Surface]:
        """The still crouch then the crouch-walk frames, facing right.

        Every frame is cropped to the still crouch's bounds, so they all scale
        alike and the feet stay on the ground line.
        """
        names = ["crouched"] + [f"crouch_walk_{i}" for i in range(1, walk_frames + 1)]
        raws = [
            pygame.image.load(img_dir / f"{name}.png").convert_alpha() for name in names
        ]
        bounds = raws[0].get_bounding_rect()
        return [
            pygame.transform.smoothscale(raw.subsurface(bounds), crouch_size)
            for raw in raws
        ]

    def frame_for(
        self, *, crouching: bool, facing_right: bool, index: int
    ) -> pygame.Surface:
        """The surface for a crouch or walk frame, facing either way."""
        if crouching:
            frames = self.crouch_right if facing_right else self.crouch_left
        else:
            frames = self.walk_right if facing_right else self.walk_left
        return frames[index % len(frames)]

    def moving_frame_indices(self, crouching: bool) -> range:
        """Frame indices the moving animation loops through.

        Walking loops every walk frame; crouch-walking skips the still crouch.
        """
        if crouching:
            return range(1, len(self.crouch_right))
        return range(len(self.walk_right))


def tint_sprite_keeping_shading(
    surface: pygame.Surface, tint: tuple[int, int, int] | None
) -> pygame.Surface:
    """Recolour a sprite: greyscale it, multiply by the tint, then brighten.

    Shading, outlines and transparency survive, so every tint still reads as the
    same character. A tint of None returns an untouched copy.
    """
    if tint is None:
        return surface.copy()
    tinted = pygame.transform.grayscale(surface)
    tinted.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
    tinted.blit(tinted.copy(), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return tinted


@dataclass
class LavaSpriteFrames:
    """Holds pre-scaled animation frames for one lava type."""

    frames: list[pygame.Surface]

    @staticmethod
    def load_unscaled_frames() -> list[pygame.Surface]:
        """Load the unscaled lava_1..lava_8 frames from assets/images."""
        img_dir = Path(__file__).resolve().parent.parent / "assets" / "images"
        return [
            pygame.image.load(img_dir / f"lava_{i}.png").convert_alpha()
            for i in range(1, 9)
        ]

    @classmethod
    def build_ground_lava_frames(
        cls,
        raw_frames: list[pygame.Surface],
        target_size: tuple[int, int],
        *,
        tint: tuple[int, int, int] | None = None,
        flip: bool = False,
    ) -> "LavaSpriteFrames":
        """Tint, scale (with crisp pixel edges) and optionally mirror raw frames."""
        frames = []
        for raw in raw_frames:
            frame = pygame.transform.scale(
                tint_sprite_keeping_shading(raw, tint), target_size
            )
            if flip:
                frame = pygame.transform.flip(frame, True, False)
            frames.append(frame)
        return cls(frames=frames)

    @classmethod
    def build_flying_lava_frames(
        cls,
        raw_frames: list[pygame.Surface],
        target_size: tuple[int, int],
        *,
        tint: tuple[int, int, int],
        flip: bool = False,
    ) -> "LavaSpriteFrames":
        """Frames for flying lava: a tinted lava body with flapping wings.

        target_size is the whole sprite, wings included. The body keeps the lava
        art's proportions in the middle; the wings fill the space either side
        and beat once per animation cycle.
        """
        height = target_size[1]
        body_width = round(height * 0.9)
        frames = []
        for index, raw in enumerate(raw_frames):
            frame = pygame.Surface(target_size, pygame.SRCALPHA)
            beat = math.cos(2 * math.pi * index / len(raw_frames))
            cls._draw_flapping_wings(frame, body_width, beat)
            body = pygame.transform.scale(
                tint_sprite_keeping_shading(raw, tint), (body_width, height)
            )
            frame.blit(body, ((target_size[0] - body_width) // 2, 0))
            if flip:
                frame = pygame.transform.flip(frame, True, False)
            frames.append(frame)
        return cls(frames=frames)

    @staticmethod
    def _draw_flapping_wings(
        frame: pygame.Surface, body_width: int, beat: float
    ) -> None:
        """Draw a wing either side of the body; beat (-1..1) raises or lowers tips."""
        width, height = frame.get_size()
        body_left = (width - body_width) // 2
        root_y = height * 0.55
        tip_y = root_y - beat * height * 0.45
        for side in (-1, 1):
            root_x = body_left + body_width * (0.25 if side < 0 else 0.75)
            wing = [
                (root_x, root_y - height * 0.2),
                (0 if side < 0 else width - 1, tip_y),
                (root_x + side * (width - body_width) * 0.25, root_y + height * 0.2),
            ]
            pygame.draw.polygon(frame, (90, 25, 20), wing)
            pygame.draw.polygon(frame, (255, 140, 40), wing, width=2)
