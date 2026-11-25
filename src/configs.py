"""Module to load configuration settings."""

import json
from dataclasses import dataclass, field
from pathlib import Path

from pygame import Vector2


def load_config(filepath=None) -> dict:
    """Load game configuration data from the JSON file in the parent directory."""
    if filepath is None:
        current_dir = Path(__file__).resolve().parent
        filepath = current_dir.parent / "config.json"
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


@dataclass
class LavaConfig:
    """Static configuration values for the lava hazard."""

    width: int = 45
    height: int = 50
    speed: float = 400.0
    spawn_delay: float = 2.5

    @classmethod
    def from_dict(cls, config: dict) -> "LavaConfig":
        """Create a LavaConfig from a raw config dictionary."""
        return cls(
            width=config.get("lava_width", 45),
            height=config.get("lava_height", 50),
            speed=config.get("lava_speed", 400.0),
        )
