"""Module to load configuration settings."""

import json
from dataclasses import dataclass, field
from pathlib import Path

import pygame
from pygame import Vector2

from config.data_structs import Difficulty, LavaArt, RaceOutcome


def load_game_config(filepath=None) -> dict:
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


def apply_difficulty_overrides(config: dict, difficulty: Difficulty | None) -> dict:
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
class LavaCharacterType:
    """One kind of lava character: its name, art, size and colour tint.

    art picks the character's frames. tint is an RGB colour applied over the
    art, or None to keep its own colours. Width follows height at aspect_ratio
    (width / height of the art, cropped to what its frames actually use) to
    keep the art's proportions. has_drawn_on_wings gives a ground character
    flapping wings so it can fly; aspect_ratio then includes the wings.
    """

    name: str
    height: int
    tint: tuple[int, int, int] | None = None
    aspect_ratio: float = 1.14
    art: LavaArt = LavaArt.MAGMA
    has_drawn_on_wings: bool = False

    @property
    def width(self) -> int:
        """Width in pixels, scaled from height to keep the sprite's proportions."""
        return round(self.height * self.aspect_ratio)

    @staticmethod
    def default_lava_types() -> tuple["LavaCharacterType", ...]:
        """Fallback when the config lists no lava types: the original magma."""
        return (LavaCharacterType("magma", 50),)

    @staticmethod
    def default_flying_types() -> tuple["LavaCharacterType", ...]:
        """Fallback when the config lists no flyer types: the winged magma."""
        return (
            LavaCharacterType(
                "winged_magma",
                40,
                aspect_ratio=2.2,
                has_drawn_on_wings=True,
            ),
        )

    @classmethod
    def from_dict(cls, data: dict) -> "LavaCharacterType":
        """Create a LavaCharacterType from one entry of the config's lava_types list.

        art defaults to the type's name, so a character only needs "art" when
        it reuses another's frames (a tinted variant, say).
        """
        tint = data.get("tint")
        return cls(
            name=data["name"],
            height=data["height"],
            tint=tuple(tint) if tint is not None else None,
            aspect_ratio=data.get("aspect_ratio", 1.14),
            art=LavaArt(data.get("art", data["name"])),
            has_drawn_on_wings=data.get("has_drawn_on_wings", False),
        )


@dataclass(frozen=True)
class LavaSpeedConfig:
    """How fast lava characters cross the screen, in pixels/second.

    Each character crosses at its own speed, picked at random between
    min_speed and max_speed. min_speed must stay fast enough for the widest,
    tallest lava to pass under a jump. min_spacing is the smallest gap, in
    pixels, a faster character may close to behind a slower one in its lane.
    """

    min_speed: float = 400.0
    max_speed: float = 400.0
    min_spacing: float = 300.0

    @classmethod
    def from_dict(cls, config: dict) -> "LavaSpeedConfig":
        """Create from lava_min_speed, lava_max_speed and lava_min_spacing.

        The speeds default to lava_speed, so a config with only lava_speed
        keeps every lava at that one speed.
        """
        base_speed = config.get("lava_speed", 400.0)
        return cls(
            min_speed=config.get("lava_min_speed", base_speed),
            max_speed=config.get("lava_max_speed", base_speed),
            min_spacing=config.get("lava_min_spacing", 300.0),
        )


@dataclass
class GroundLavaConfig:
    """Static configuration values for the lava hazards."""

    speeds: LavaSpeedConfig = field(default_factory=LavaSpeedConfig)
    spawn_delay: float = 1.5
    min_gap: float = 1.0
    max_gap: float = 2.0
    max_per_side: int = 3
    types: tuple[LavaCharacterType, ...] = field(
        default_factory=LavaCharacterType.default_lava_types
    )

    @classmethod
    def from_dict(
        cls, config: dict, difficulty: Difficulty | None = None
    ) -> "GroundLavaConfig":
        """Create a GroundLavaConfig from a raw config dictionary.

        With a difficulty, that level's entry in config["difficulties"] overrides
        the top-level lava_* values. lava_max_height leaves out taller types.
        """
        config = apply_difficulty_overrides(config, difficulty)
        raw_types = config.get("lava_types")
        types = (
            tuple(LavaCharacterType.from_dict(t) for t in raw_types)
            if raw_types
            else LavaCharacterType.default_lava_types()
        )
        max_height = config.get("lava_max_height")
        if max_height is not None:
            types = tuple(t for t in types if t.height <= max_height)
            if not types:
                raise ValueError(f"No lava type is {max_height}px tall or shorter")

        return cls(
            speeds=LavaSpeedConfig.from_dict(config),
            spawn_delay=config.get("lava_spawn_delay", 1.5),
            min_gap=config.get("lava_min_gap", 1.0),
            max_gap=config.get("lava_max_gap", 2.0),
            max_per_side=config.get("lava_max_per_side", 3),
            types=types,
        )


@dataclass(frozen=True)
class FlyingLavaConfig:
    """Flying lava: characters that cross at head height.

    The player crouches to let them pass. types are the flying characters,
    taken in turn. clear_gap is how long the screen stays free of ground lava
    before and after a flyer, so the player is never asked to crouch and jump
    at once.
    """

    types: tuple[LavaCharacterType, ...] = field(
        default_factory=LavaCharacterType.default_flying_types
    )
    spawn_delay: float = 6.0
    min_gap: float = 6.0
    max_gap: float = 9.0
    clear_gap: float = 1.0

    @classmethod
    def from_dict(
        cls, config: dict, difficulty: Difficulty | None = None
    ) -> "FlyingLavaConfig":
        """Create from flyer_* values, with a difficulty's overrides applied."""
        config = apply_difficulty_overrides(config, difficulty)
        defaults = cls()
        raw_types = config.get("flyer_types")
        return cls(
            types=(
                tuple(LavaCharacterType.from_dict(t) for t in raw_types)
                if raw_types
                else defaults.types
            ),
            spawn_delay=config.get("flyer_spawn_delay", defaults.spawn_delay),
            min_gap=config.get("flyer_min_gap", defaults.min_gap),
            max_gap=config.get("flyer_max_gap", defaults.max_gap),
            clear_gap=config.get("flyer_clear_gap", defaults.clear_gap),
        )


@dataclass(frozen=True)
class MobileTouchZonesConfig:
    """Where the touch zones are, as fractions (0..1) of the screen size.

    The left half (x < action_zone_start_x) steers by dragging. The right
    half is split by height: a tap above crouch_zone_start_y jumps, and a
    finger held below it crouches. drag_threshold is how far a steering
    finger must move before the player walks.
    """

    drag_threshold: float = 0.03
    action_zone_start_x: float = 0.5
    crouch_zone_start_y: float = 0.65


@dataclass(frozen=True)
class TouchZoneGuidesConfig:
    """Look of the faint touch-zone guides shown to mobile players."""

    controls_text: str = (
        "Drag on the left to move  -  Tap JUMP  -  Hold CROUCH under flying lava"
    )
    alpha: int = 70
    action_button_radius: int = 70
    margin: int = 40


@dataclass(frozen=True)
class HudConfig:
    """Lives, Game Over timing and touch guides for the heads-up display."""

    max_lives: int = 3
    game_over_duration: float = 2.0
    touch_hints: TouchZoneGuidesConfig = field(default_factory=TouchZoneGuidesConfig)


@dataclass(frozen=True)
class StartMenuText:
    """Words shown on the start menu."""

    title: str = "SELECT A DIFFICULTY:"
    desktop_hint: str = "Arrows or A/D + SPACE, 1-3, or click  -  TAB: 1 or 2 players"
    mobile_hint: str = "Tap a difficulty to start"
    desktop_controls: str = (
        "A/D to move  -  W to jump  -  S to crouch under flying lava"
    )
    mode_labels: tuple[str, str] = ("1 PLAYER", "2 PLAYERS")


@dataclass(frozen=True)
class LobbyReadyStatusText:
    """Status lines once both players are in the lobby, by who has readied up.

    Both players readying up starts the race, at the host's difficulty.
    """

    nobody: str = "Both players are here: press READY UP"
    you: str = "You're ready: waiting for the other player"
    rival: str = "The other player is ready: press READY UP"


@dataclass(frozen=True)
class LobbyStatusText:
    """Status lines shown under the difficulties in two-player mode."""

    join_code: str = "JOIN CODE: {code}"
    unavailable: str = "2 players needs the web version of the game"
    connecting: str = "Connecting..."
    waiting: str = "Waiting for the other player"
    racing: str = "Waiting for the other player to finish their run"
    error: str = "No connection: switch to 1 PLAYER and back to retry"
    ready: LobbyReadyStatusText = field(default_factory=LobbyReadyStatusText)


@dataclass(frozen=True)
class LobbyButtonLabels:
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
class StartMenuLayout:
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


@dataclass(frozen=True)
class StartMenuKeyBindings:
    """Keyboard bindings for the start menu."""

    previous: tuple[int, ...] = (pygame.K_LEFT, pygame.K_UP, pygame.K_a, pygame.K_w)
    next: tuple[int, ...] = (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_d, pygame.K_s)
    confirm: tuple[int, ...] = (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER)
    choose: tuple[int, ...] = (pygame.K_1, pygame.K_2, pygame.K_3)
    toggle_mode: tuple[int, ...] = (pygame.K_TAB,)
    join: tuple[int, ...] = (pygame.K_j,)


@dataclass(frozen=True)
class JoinCodeFormat:
    """What a join code looks like. Must match web/src/multiplayer/joinCode.ts."""

    alphabet: str = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    length: int = 6


@dataclass(frozen=True)
class JoinCodePadText:
    """Words on the join-code pad."""

    title: str = "ENTER YOUR FRIEND'S JOIN CODE"
    empty_slot: str = "_"
    delete: str = "DEL"
    join: str = "JOIN"
    cancel: str = "CANCEL"


@dataclass(frozen=True)
class JoinCodePadLayout:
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
class JoinCodePadKeyBindings:
    """Keyboard bindings for the join-code pad (characters are typed directly)."""

    delete: tuple[int, ...] = (pygame.K_BACKSPACE, pygame.K_DELETE)
    submit: tuple[int, ...] = (pygame.K_RETURN, pygame.K_KP_ENTER)
    cancel: tuple[int, ...] = (pygame.K_ESCAPE,)


@dataclass(frozen=True)
class JoinCodePadConfig:
    """The join-code pad: the code's format, its words, layout and keys."""

    code: JoinCodeFormat = field(default_factory=JoinCodeFormat)
    text: JoinCodePadText = field(default_factory=JoinCodePadText)
    layout: JoinCodePadLayout = field(default_factory=JoinCodePadLayout)
    keys: JoinCodePadKeyBindings = field(default_factory=JoinCodePadKeyBindings)


@dataclass(frozen=True)
class StartMenuConfig:
    """Everything the start menu needs: its text, layout and keys."""

    text: StartMenuText = field(default_factory=StartMenuText)
    lobby: LobbyStatusText = field(default_factory=LobbyStatusText)
    lobby_buttons: LobbyButtonLabels = field(default_factory=LobbyButtonLabels)
    layout: StartMenuLayout = field(default_factory=StartMenuLayout)
    keys: StartMenuKeyBindings = field(default_factory=StartMenuKeyBindings)
    join_pad: JoinCodePadConfig = field(default_factory=JoinCodePadConfig)


@dataclass(frozen=True)
class RivalStatusText:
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

    def headline_for_outcome(self, outcome: RaceOutcome) -> str:
        """The headline for a race outcome (fields are named after the outcomes)."""
        return getattr(self, outcome.value)


@dataclass(frozen=True)
class RivalGhostConfig:
    """How the other player's runner (their "ghost") looks in your arena.

    follow_rate is how quickly the ghost glides to each new position it hears
    about (per second), so a few updates a second still look smooth.
    """

    tint: tuple[int, int, int] = (110, 180, 255)
    alpha: int = 150
    follow_rate: float = 18.0


@dataclass(frozen=True)
class RivalPanelConfig:
    """Where and how the rival's status and the race result are drawn."""

    text: RivalStatusText = field(default_factory=RivalStatusText)
    result: RaceResultText = field(default_factory=RaceResultText)
    status_topright: tuple[int, int] = (30, 60)
    result_offset_y: int = 30
    status_font_size: int = 26
    result_font_size: int = 44


@dataclass(frozen=True)
class BackdropSkyPalette:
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
class BackdropGroundPalette:
    """Colours for the cratered ash ground."""

    base: tuple[int, int, int] = (152, 130, 112)
    shade: tuple[int, int, int] = (132, 112, 98)
    highlight: tuple[int, int, int] = (170, 148, 128)
    rim: tuple[int, int, int] = (188, 166, 144)
    crater: tuple[int, int, int] = (96, 78, 70)
    crater_floor: tuple[int, int, int] = (116, 96, 84)
    glow: tuple[int, int, int] = (150, 54, 30)


@dataclass(frozen=True)
class VolcanoBackdropConfig:
    """The 8-bit volcano backdrop: painted at 1/pixel_scale size, then scaled up.

    text_area (x, y, width, height on the full-size screen) is where the menu
    writes; bright lava and embers stay out of it so white text stays readable.
    The seed fixes crater and ember placement, so the scene is the same each run.
    """

    pixel_scale: int = 4
    seed: int = 11
    crater_count: int = 12
    text_area: tuple[int, int, int, int] = (180, 16, 920, 334)
    sky: BackdropSkyPalette = field(default_factory=BackdropSkyPalette)
    ground: BackdropGroundPalette = field(default_factory=BackdropGroundPalette)
