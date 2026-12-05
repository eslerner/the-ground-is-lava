"""Module to load configuration settings."""

import json
from dataclasses import dataclass, field
from pathlib import Path

import pygame
from pygame import Vector2

from data_structs import Difficulty


def load_config(filepath=None) -> dict:
    """Load game configuration data from the JSON file in the parent directory."""
    if filepath is None:
        current_dir = Path(__file__).resolve().parent
        filepath = current_dir / "config.json"
    else:
        filepath = Path(filepath)

    if not filepath.exists():
        raise FileNotFoundError(f"Configuration file not found at: {filepath}")

    with open(filepath, "r", encoding="UTF-8") as f:
        return json.load(f)


@dataclass
class PlayerConfig:
    """Static configuration values for the player."""

    spawn_pos: Vector2 = field(default_factory=lambda: Vector2(0, 0))
    radius: int = 40
    speed: float = 300.0
    gravity: float = -1400.0
    jump_power: float = 520.0

    @classmethod
    def from_dict(cls, config: dict, x: float = 0.0, y: float = 0.0) -> "PlayerConfig":
        """Create a PlayerConfig from a raw config dictionary and spawn coordinates."""
        return cls(
            spawn_pos=Vector2(x, y),
            radius=config.get("player_radius", 40),
            speed=config.get("player_speed", 300.0),
            gravity=config.get("gravity", -1400.0),
            jump_power=config.get("jump_power", 520.0),
        )


@dataclass(frozen=True)
class LavaType:
    """One kind of lava character: its name, size and colour tint.

    tint is an RGB colour applied over the base lava art, or None to keep the
    original orange look. Width follows height at aspect_ratio (width / height
    of the source lava art) to keep the art's proportions.
    """

    name: str
    height: int
    tint: tuple[int, int, int] | None = None
    aspect_ratio: float = 0.9

    @property
    def width(self) -> int:
        """Width in pixels, scaled from height to keep the sprite's proportions."""
        return round(self.height * self.aspect_ratio)

    @staticmethod
    def defaults() -> tuple["LavaType", ...]:
        """Fallback when the config lists no lava types: the original magma."""
        return (LavaType("magma", 50),)

    @classmethod
    def from_dict(cls, data: dict) -> "LavaType":
        """Create a LavaType from one entry of the config's lava_types list."""
        tint = data.get("tint")
        return cls(
            name=data["name"],
            height=data["height"],
            tint=tuple(tint) if tint is not None else None,
        )


@dataclass
class LavaConfig:
    """Static configuration values for the lava hazards."""

    speed: float = 400.0
    spawn_delay: float = 1.5
    min_gap: float = 1.0
    max_gap: float = 2.0
    max_per_side: int = 3
    types: tuple[LavaType, ...] = field(default_factory=LavaType.defaults)

    @classmethod
    def from_dict(
        cls, config: dict, difficulty: Difficulty | None = None
    ) -> "LavaConfig":
        """Create a LavaConfig from a raw config dictionary.

        With a difficulty, that level's entry in config["difficulties"] overrides
        the top-level lava_* values. lava_max_height leaves out taller types.
        """
        if difficulty is not None:
            overrides = config.get("difficulties", {}).get(difficulty.value, {})
            config = {**config, **overrides}

        raw_types = config.get("lava_types")
        types = (
            tuple(LavaType.from_dict(t) for t in raw_types)
            if raw_types
            else LavaType.defaults()
        )
        max_height = config.get("lava_max_height")
        if max_height is not None:
            types = tuple(t for t in types if t.height <= max_height)
            if not types:
                raise ValueError(f"No lava type is {max_height}px tall or shorter")

        return cls(
            speed=config.get("lava_speed", 400.0),
            spawn_delay=config.get("lava_spawn_delay", 1.5),
            min_gap=config.get("lava_min_gap", 1.0),
            max_gap=config.get("lava_max_gap", 2.0),
            max_per_side=config.get("lava_max_per_side", 3),
            types=types,
        )


@dataclass(frozen=True)
class TouchHintsConfig:
    """Look of the faint touch-zone guides shown to mobile players."""

    controls_text: str = "Drag on the left to move  -  Touch the right to jump"
    alpha: int = 70
    jump_button_radius: int = 70
    margin: int = 40


@dataclass(frozen=True)
class HudConfig:
    """Lives, Game Over timing and touch guides for the heads-up display."""

    max_lives: int = 3
    game_over_duration: float = 2.0
    touch_hints: TouchHintsConfig = field(default_factory=TouchHintsConfig)


@dataclass(frozen=True)
class MenuText:
    """Words shown on the difficulty menu."""

    title: str = "SELECT A DIFFICULTY:"
    desktop_hint: str = "Arrows or A/D, then SPACE  -  or press 1, 2, 3  -  or click"
    mobile_hint: str = "Tap a difficulty to start"


@dataclass(frozen=True)
class MenuLayout:
    """Where the difficulty menu draws, on a 1280x720 screen.

    Everything sits on the dark upper half (the ground starts at y=360).
    """

    button_size: tuple[int, int] = (260, 90)
    button_gap: int = 40
    title_y: int = 105
    buttons_y: int = 205
    hint_y: int = 285
    controls_y: int = 325
    highlight_color: tuple[int, int, int] = (255, 120, 30)


@dataclass(frozen=True)
class MenuKeys:
    """Keyboard bindings for the difficulty menu."""

    previous: tuple[int, ...] = (pygame.K_LEFT, pygame.K_UP, pygame.K_a, pygame.K_w)
    next: tuple[int, ...] = (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_d, pygame.K_s)
    confirm: tuple[int, ...] = (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER)
    choose: tuple[int, ...] = (pygame.K_1, pygame.K_2, pygame.K_3)


@dataclass(frozen=True)
class MenuConfig:
    """Everything the difficulty menu needs: its text, layout and keys."""

    text: MenuText = field(default_factory=MenuText)
    layout: MenuLayout = field(default_factory=MenuLayout)
    keys: MenuKeys = field(default_factory=MenuKeys)
