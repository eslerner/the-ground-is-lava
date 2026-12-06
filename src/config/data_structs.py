"""A module to hold data structures for the ground is lava game."""

from enum import IntEnum, StrEnum


class Colors(StrEnum):
    """Named colors."""

    BLACK = "black"
    RED = "red"
    ORANGE = "orange"
    WHITE = "white"
    GREY = "gray45"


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


class PlayerMode(IntEnum):
    """How many people play: alone, or a two-player race over the network."""

    SOLO = 1
    DUO = 2


class LobbyRole(StrEnum):
    """This player's place in a two-player lobby, as the web page reports it."""

    NONE = "none"
    HOST = "host"
    GUEST = "guest"


class LobbyPhase(StrEnum):
    """Where the two-player lobby is, as the web page reports it.

    UNAVAILABLE: no web page (desktop run), so two players can't connect.
    IDLE: not in a lobby.
    CONNECTING: making a join code, or joining someone else's.
    WAITING: hosting with a join code, but nobody has joined yet.
    READY: both players are in, nobody is mid-race, and nobody has readied up.
    YOU_READY: this player has readied up; waiting for the other one.
    RIVAL_READY: the other player has readied up; waiting for this one.
    RACING: a race is on and someone is still playing it.
    ERROR: the connection failed or was lost.
    """

    UNAVAILABLE = "unavailable"
    IDLE = "idle"
    CONNECTING = "connecting"
    WAITING = "waiting"
    READY = "ready"
    YOU_READY = "you-ready"
    RIVAL_READY = "rival-ready"
    RACING = "racing"
    ERROR = "error"


class RaceOutcome(StrEnum):
    """How a finished two-player race went for this player."""

    WON = "won"
    LOST = "lost"
    TIED = "tied"


class InviteStatus(StrEnum):
    """What happened to the last request to copy the invite link."""

    NONE = "none"
    COPIED = "copied"
    FAILED = "failed"


class LobbyButton(IntEnum):
    """The two-player buttons under the lobby status line, left to right."""

    READY = 0
    JOIN = 1
    COPY = 2


class PageMessageType(StrEnum):
    """Kinds of message the game posts to the web page around it."""

    GAME_OVER = "GAME_OVER"
    PLAYER_MODE = "PLAYER_MODE"
    READY = "READY"
    PROGRESS = "PROGRESS"
    POSE = "POSE"
    JOIN = "JOIN"
    COPY_INVITE = "COPY_INVITE"


class PageStorageKey(StrEnum):
    """sessionStorage keys the web page writes for the game to read."""

    LOBBY = "the_ground_is_lava_lobby"


class StateKeys(StrEnum):
    """Named states."""

    RUNNING = "running"
    DT = "dt"
    DIFFICULTY = "difficulty"
    PLAYER_MODE = "player_mode"
    PLAYER_POS = "player_pos"
    JUMP_Z = "jump_z"
    JUMP_VEL = "jump_vel"
    IS_JUMPING = "is_jumping"
