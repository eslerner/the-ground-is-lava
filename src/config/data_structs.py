"""A module to hold data structures for the ground is lava game."""

from enum import IntEnum, StrEnum


class PygameColorName(StrEnum):
    """Named colors."""

    BLACK = "black"
    WHITE = "white"
    GREY = "gray45"


class TravelDirection(IntEnum):
    """Horizontal travel direction; the value is the sign of the x velocity."""

    LEFT_TO_RIGHT = 1
    RIGHT_TO_LEFT = -1


class Difficulty(StrEnum):
    """Selectable difficulty levels, in menu order. Values key config.json."""

    EASY = "easy"
    MID = "mid"
    HARD = "hard"


class LavaArt(StrEnum):
    """Which character art a lava type is drawn with.

    Each value names the lava_<value>_1..8.png frames in assets/images. Every
    character is a kind of volcanic rock with its own shape and animation.
    """

    MAGMA = "magma"  # the original molten blob
    PUMICE = "pumice"  # light, holey rock that floats and bobs
    OBSIDIAN = "obsidian"  # glassy black shard with a travelling sparkle
    BASALT = "basalt"  # stack of hexagonal columns that march
    SCORIA = "scoria"  # round bubbly rock that rolls
    PAHOEHOE = "pahoehoe"  # smooth ropy lava that inches along
    AA = "aa"  # jagged clinker rubble that hops
    # Flying characters (each art already includes its own way of flying).
    VOLCANIC_BOMB = "volcanic_bomb"  # molten rock flung from a volcano, flame trail
    CINDER_BAT = "cinder_bat"  # ash-dark bat with a glowing ember belly
    ASH_CLOUD = "ash_cloud"  # grumpy ash plume with volcanic lightning
    PELES_TEAR = "peles_tear"  # crying droplet of volcanic glass


class FlyingLavaPhase(StrEnum):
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


class PointerEventPhase(StrEnum):
    """Stage of a finger or mouse button: landing, moving, or lifting."""

    PRESS = "press"
    MOTION = "motion"
    RELEASE = "release"


class MobileTouchZone(StrEnum):
    """The part of a phone screen a finger lands on, which sets its role."""

    MOVE = "move"
    JUMP = "jump"
    CROUCH = "crouch"


class PlayerCountMode(IntEnum):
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


class InviteLinkCopyStatus(StrEnum):
    """What happened to the last request to copy the invite link."""

    NONE = "none"
    COPIED = "copied"
    FAILED = "failed"


class LobbyButton(IntEnum):
    """The two-player buttons under the lobby status line, left to right."""

    READY = 0
    JOIN = 1
    COPY = 2


class WebPageMessageType(StrEnum):
    """Kinds of message the game posts to the web page around it."""

    GAME_OVER = "GAME_OVER"
    PLAYER_MODE = "PLAYER_MODE"
    READY = "READY"
    PROGRESS = "PROGRESS"
    POSE = "POSE"
    JOIN = "JOIN"
    COPY_INVITE = "COPY_INVITE"


class WebPageStorageKey(StrEnum):
    """sessionStorage keys the web page writes for the game to read."""

    LOBBY = "the_ground_is_lava_lobby"


class GameStateKey(StrEnum):
    """Named states."""

    RUNNING = "running"
    DT = "dt"
    DIFFICULTY = "difficulty"
    PLAYER_MODE = "player_mode"
