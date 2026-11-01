"""A module to hold data structures for the ground is lava game."""

from enum import StrEnum


class Colors(StrEnum):
    BLACK = "black"
    RED = "red"
    DARKGREY = "darkgrey"
    ORANGE = "orange"


class StateKeys(StrEnum):
    RUNNING = "running"
    DT = "dt"
    PLAYER_POS = "player_pos"
    JUMP_Z = "jump_z"
    JUMP_VEL = "jump_vel"
    IS_JUMPING = "is_jumping"
