"""Module to load configuration settings."""

import json
from dataclasses import dataclass, field
from pathlib import Path

import pygame
from pygame import Vector2

from config.data_structs import Difficulty, RaceOutcome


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


def with_difficulty(config: dict, difficulty: Difficulty | None) -> dict:
    """The config with a difficulty's overrides (config["difficulties"]) applied."""
    if difficulty is None:
        return config
    return {**config, **config.get("difficulties", {}).get(difficulty.value, {})}


@dataclass
class PlayerConfig:
    """Static configuration values for the player."""

    spawn_pos: Vector2 = field(default_factory=lambda: Vector2(0, 0))
    radius: int = 40
    speed: float = 300.0
    gravity: float = -1400.0
    jump_power: float = 520.0
    crouch_ratio: float = 0.8  # crouched height / standing height
    crouch_speed_ratio: float = 0.6  # crouch-walk speed / walking speed

    @property
    def standing_height(self) -> int:
        """Height of the player's sprite and hitbox when standing."""
        return self.radius * 2

    @property
    def crouching_height(self) -> int:
        """Height of the player's sprite and hitbox when crouched."""
        return int(self.standing_height * self.crouch_ratio)

    @property
    def jump_airtime(self) -> float:
        """Seconds from take-off to landing."""
        return 2 * self.jump_power / -self.gravity

    @classmethod
    def from_dict(cls, config: dict, x: float = 0.0, y: float = 0.0) -> "PlayerConfig":
        """Create a PlayerConfig from a raw config dictionary and spawn coordinates."""
        return cls(
            spawn_pos=Vector2(x, y),
            radius=config.get("player_radius", 40),
            speed=config.get("player_speed", 300.0),
            gravity=config.get("gravity", -1400.0),
            jump_power=config.get("jump_power", 520.0),
            crouch_ratio=config.get("player_crouch_ratio", 0.8),
            crouch_speed_ratio=config.get("player_crouch_speed_ratio", 0.6),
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
        config = with_difficulty(config, difficulty)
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
class FlyingLavaConfig:
    """Flying lava: a winged lava that crosses at head height (desktop only).

    The player crouches to let it pass. clear_gap is how long the screen stays
    free of ground lava before and after a flyer, so the player is never asked
    to crouch and jump at once. aspect_ratio is the full width (wings
    included) over the height.
    """

    height: int = 30
    aspect_ratio: float = 2.2
    tint: tuple[int, int, int] = (255, 190, 60)
    spawn_delay: float = 6.0
    min_gap: float = 6.0
    max_gap: float = 9.0
    clear_gap: float = 1.0

    @property
    def lava_type(self) -> LavaType:
        """The flyer as a lava type, sized wings and all."""
        return LavaType("flyer", self.height, self.tint, self.aspect_ratio)

    @classmethod
    def from_dict(
        cls, config: dict, difficulty: Difficulty | None = None
    ) -> "FlyingLavaConfig":
        """Create from flyer_* values, with a difficulty's overrides applied."""
        config = with_difficulty(config, difficulty)
        defaults = cls()
        return cls(
            height=config.get("flyer_height", defaults.height),
            aspect_ratio=defaults.aspect_ratio,
            tint=tuple(config.get("flyer_tint", defaults.tint)),
            spawn_delay=config.get("flyer_spawn_delay", defaults.spawn_delay),
            min_gap=config.get("flyer_min_gap", defaults.min_gap),
            max_gap=config.get("flyer_max_gap", defaults.max_gap),
            clear_gap=config.get("flyer_clear_gap", defaults.clear_gap),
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
    """Words shown on the start menu."""

    title: str = "SELECT A DIFFICULTY:"
    desktop_hint: str = "Arrows or A/D + SPACE, 1-3, or click  -  TAB: 1 or 2 players"
    mobile_hint: str = "Tap a difficulty to start"
    desktop_controls: str = (
        "A/D to move  -  W to jump  -  S to crouch under flying lava"
    )
    mode_labels: tuple[str, str] = ("1 PLAYER", "2 PLAYERS")


@dataclass(frozen=True)
class ReadyText:
    """Status lines once both players are in the lobby, by who has readied up.

    Both players readying up starts the race, at the host's difficulty.
    """

    nobody: str = "Both players are here: press READY UP"
    you: str = "You're ready: waiting for the other player"
    rival: str = "The other player is ready: press READY UP"


@dataclass(frozen=True)
class LobbyText:
    """Status lines shown under the difficulties in two-player mode."""

    join_code: str = "JOIN CODE: {code}"
    unavailable: str = "2 players needs the web version of the game"
    connecting: str = "Connecting..."
    waiting: str = "Waiting for the other player"
    racing: str = "Waiting for the other player to finish their run"
    error: str = "No connection: switch to 1 PLAYER and back to retry"
    ready: ReadyText = field(default_factory=ReadyText)


@dataclass(frozen=True)
class LobbyButtonText:
    """Labels of the two-player buttons under the lobby status line."""

    ready_up: str = "READY UP"
    ready: str = "READY!"
    join: str = "JOIN A GAME"
    copy: str = "COPY LINK"
    copied: str = "LINK COPIED!"
    copy_failed: str = "COPY FAILED"


@dataclass(frozen=True)
class ButtonRowStyle:
    """Size, spacing, vertical position and look of one row of menu buttons."""

    button_size: tuple[int, int]
    gap: int
    center_y: int
    font_size: int
    highlight_color: tuple[int, int, int] = (255, 120, 30)
    border_radius: int = 14
    border_width: int = 4


@dataclass(frozen=True)
class MenuLayout:
    """Where the start menu draws, on a 1280x720 screen.

    Everything sits on the dark upper half (the ground starts at y=360). In
    two-player mode the lobby status and START button replace the hint lines.
    """

    modes: ButtonRowStyle = field(
        default_factory=lambda: ButtonRowStyle((220, 50), 24, 48, 28)
    )
    difficulties: ButtonRowStyle = field(
        default_factory=lambda: ButtonRowStyle((240, 76), 40, 180, 36)
    )
    lobby_buttons: ButtonRowStyle = field(
        default_factory=lambda: ButtonRowStyle((230, 54), 24, 312, 28)
    )
    title_y: int = 112
    hint_y: int = 262
    controls_y: int = 302
    status_y: int = 258

    @property
    def highlight_color(self) -> tuple[int, int, int]:
        """Fill colour of the selected difficulty."""
        return self.difficulties.highlight_color


@dataclass(frozen=True)
class MenuKeys:
    """Keyboard bindings for the start menu."""

    previous: tuple[int, ...] = (pygame.K_LEFT, pygame.K_UP, pygame.K_a, pygame.K_w)
    next: tuple[int, ...] = (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_d, pygame.K_s)
    confirm: tuple[int, ...] = (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER)
    choose: tuple[int, ...] = (pygame.K_1, pygame.K_2, pygame.K_3)
    toggle_mode: tuple[int, ...] = (pygame.K_TAB,)
    join: tuple[int, ...] = (pygame.K_j,)


@dataclass(frozen=True)
class JoinCode:
    """What a join code looks like. Must match web/src/multiplayer/joinCode.ts."""

    alphabet: str = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    length: int = 6


@dataclass(frozen=True)
class JoinPadText:
    """Words on the join-code pad."""

    title: str = "ENTER YOUR FRIEND'S JOIN CODE"
    empty_slot: str = "_"
    delete: str = "DEL"
    join: str = "JOIN"
    cancel: str = "CANCEL"


@dataclass(frozen=True)
class JoinPadLayout:
    """Where the join-code pad draws: a dimmed overlay over the whole screen.

    keys is the first row of character keys; each next row is row_step lower.
    """

    title_y: int = 110
    code_y: int = 185
    keys: ButtonRowStyle = field(
        default_factory=lambda: ButtonRowStyle((66, 56), 10, 270, 26)
    )
    row_step: int = 68
    keys_per_row: int = 8
    actions: ButtonRowStyle = field(
        default_factory=lambda: ButtonRowStyle((220, 60), 40, 560, 32)
    )
    overlay_alpha: int = 225


@dataclass(frozen=True)
class JoinPadKeys:
    """Keyboard bindings for the join-code pad (characters are typed directly)."""

    delete: tuple[int, ...] = (pygame.K_BACKSPACE, pygame.K_DELETE)
    submit: tuple[int, ...] = (pygame.K_RETURN, pygame.K_KP_ENTER)
    cancel: tuple[int, ...] = (pygame.K_ESCAPE,)


@dataclass(frozen=True)
class JoinPadConfig:
    """The join-code pad: the code's format, its words, layout and keys."""

    code: JoinCode = field(default_factory=JoinCode)
    text: JoinPadText = field(default_factory=JoinPadText)
    layout: JoinPadLayout = field(default_factory=JoinPadLayout)
    keys: JoinPadKeys = field(default_factory=JoinPadKeys)


@dataclass(frozen=True)
class MenuConfig:
    """Everything the start menu needs: its text, layout and keys."""

    text: MenuText = field(default_factory=MenuText)
    lobby: LobbyText = field(default_factory=LobbyText)
    lobby_buttons: LobbyButtonText = field(default_factory=LobbyButtonText)
    layout: MenuLayout = field(default_factory=MenuLayout)
    keys: MenuKeys = field(default_factory=MenuKeys)
    join_pad: JoinPadConfig = field(default_factory=JoinPadConfig)


@dataclass(frozen=True)
class RivalText:
    """Words for the other player's progress during a race."""

    waiting: str = "RIVAL: getting ready"
    playing: str = "RIVAL: {score}  -  LIVES: {lives}"
    finished: str = "RIVAL: out at {score}"
    left: str = "RIVAL: left the game"


@dataclass(frozen=True)
class RaceResultText:
    """Words for how a race ended for this player."""

    pending: str = "Waiting for your rival to finish..."
    won: str = "YOU WIN!"
    lost: str = "YOU LOSE"
    tied: str = "IT'S A TIE!"

    def outcome(self, outcome: RaceOutcome) -> str:
        """The headline for a race outcome (fields are named after the outcomes)."""
        return getattr(self, outcome.value)


@dataclass(frozen=True)
class GhostConfig:
    """How the other player's runner (their "ghost") looks in your arena.

    follow_rate is how quickly the ghost glides to each new position it hears
    about (per second), so a few updates a second still look smooth.
    """

    tint: tuple[int, int, int] = (110, 180, 255)
    alpha: int = 150
    follow_rate: float = 18.0


@dataclass(frozen=True)
class RivalConfig:
    """Where and how the rival's status and the race result are drawn."""

    text: RivalText = field(default_factory=RivalText)
    result: RaceResultText = field(default_factory=RaceResultText)
    status_topright: tuple[int, int] = (30, 60)
    result_offset_y: int = 30
    status_font_size: int = 26
    result_font_size: int = 44


@dataclass(frozen=True)
class SkyPalette:
    """Colours for the volcano sky, darkest (top) to the glowing horizon."""

    bands: tuple[tuple[int, int, int], ...] = (
        (14, 6, 20),
        (22, 8, 26),
        (34, 10, 30),
        (50, 14, 32),
        (70, 18, 30),
        (96, 26, 28),
    )
    far_ridge: tuple[int, int, int] = (44, 16, 30)
    volcano: tuple[int, int, int] = (28, 12, 22)
    volcano_lit: tuple[int, int, int] = (50, 22, 34)
    lava: tuple[int, int, int] = (236, 88, 24)
    lava_hot: tuple[int, int, int] = (255, 204, 72)
    smoke: tuple[int, int, int] = (58, 34, 44)


@dataclass(frozen=True)
class GroundPalette:
    """Colours for the cratered ash ground."""

    base: tuple[int, int, int] = (152, 130, 112)
    shade: tuple[int, int, int] = (132, 112, 98)
    highlight: tuple[int, int, int] = (170, 148, 128)
    rim: tuple[int, int, int] = (188, 166, 144)
    crater: tuple[int, int, int] = (96, 78, 70)
    crater_floor: tuple[int, int, int] = (116, 96, 84)
    glow: tuple[int, int, int] = (150, 54, 30)


@dataclass(frozen=True)
class BackgroundConfig:
    """The 8-bit volcano backdrop: painted at 1/pixel_scale size, then scaled up.

    text_area (x, y, width, height on the full-size screen) is where the menu
    writes; bright lava and embers stay out of it so white text stays readable.
    The seed fixes crater and ember placement, so the scene is the same each run.
    """

    pixel_scale: int = 4
    seed: int = 11
    crater_count: int = 12
    text_area: tuple[int, int, int, int] = (180, 16, 920, 334)
    sky: SkyPalette = field(default_factory=SkyPalette)
    ground: GroundPalette = field(default_factory=GroundPalette)
