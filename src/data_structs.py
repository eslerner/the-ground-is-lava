"""A module to hold data structures for the ground is lava game."""

from enum import IntEnum, StrEnum


class Colors(StrEnum):
    """Named colors."""

    BLACK = "black"
    RED = "red"
    DARKGREY = "darkgrey"
    ORANGE = "orange"
    WHITE = "white"


class Direction(IntEnum):
    """Horizontal travel direction; the value is the sign of the x velocity."""

    LEFT_TO_RIGHT = 1
    RIGHT_TO_LEFT = -1


class Difficulty(StrEnum):
    """Selectable difficulty levels, in menu order. Values key config.json."""

    EASY = "easy"
    MID = "mid"
    HARD = "hard"


class FlyerPhase(StrEnum):
    """Where the flying-lava cycle is; ground lava is held back outside GROUND.

    GROUND: normal play, counting down to the next flyer.
    WAITING: a flyer is due; no new ground lava, waiting for the screen to clear.
    FLYING: a flyer is crossing.
    COOLDOWN: the flyer has gone; a short pause before ground lava returns.
    """

    GROUND = "ground"
    WAITING = "waiting"
    FLYING = "flying"
    COOLDOWN = "cooldown"


class MobileUserAgentToken(StrEnum):
    """Lowercase user-agent fragments that identify a phone or tablet browser."""

    IPHONE = "iphone"
    IPAD = "ipad"
    IPOD = "ipod"
    ANDROID = "android"
    MOBILE = "mobile"
    WINDOWS_PHONE = "windows phone"


class PointerPhase(StrEnum):
    """Stage of a finger or mouse button: landing, moving, or lifting."""

    PRESS = "press"
    MOTION = "motion"
    RELEASE = "release"


class StateKeys(StrEnum):
    """Named states."""

    RUNNING = "running"
    DT = "dt"
    DIFFICULTY = "difficulty"
    PLAYER_POS = "player_pos"
    JUMP_Z = "jump_z"
    JUMP_VEL = "jump_vel"
    IS_JUMPING = "is_jumping"
