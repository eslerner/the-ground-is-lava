"""A module to hold data structures for the ground is lava game."""

from enum import StrEnum


class Colors(StrEnum):
    """Named colors."""

    BLACK = "black"
    RED = "red"
    DARKGREY = "darkgrey"
    ORANGE = "orange"
    WHITE = "white"


class StateKeys(StrEnum):
    """Named states."""

    RUNNING = "running"
    DT = "dt"
    PLAYER_POS = "player_pos"
    JUMP_Z = "jump_z"
    JUMP_VEL = "jump_vel"
    IS_JUMPING = "is_jumping"
