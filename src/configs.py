"""Module to load configuration settings."""

import json
from dataclasses import dataclass, field
from pathlib import Path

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
    original orange look. Width follows height to keep the art's proportions.
    """

    name: str
    height: int
    tint: tuple[int, int, int] | None = None

    ASPECT_RATIO = 0.9  # width / height of the source lava art

    @property
    def width(self) -> int:
        """Width in pixels, scaled from height to keep the sprite's proportions."""
        return round(self.height * self.ASPECT_RATIO)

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
