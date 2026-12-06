"""The two-player lobby as the web page reports it, read from JSON.

The page (web/src/multiplayer) owns the network connection. It writes a
snapshot of the lobby to sessionStorage; the game reads it every frame. Bad or
missing fields fall back to safe defaults, so a broken snapshot never crashes
the game.
"""

import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from config.data_structs import (
    Difficulty,
    InviteStatus,
    LobbyPhase,
    LobbyRole,
    RaceOutcome,
)
from entities.pose import PlayerPose


def _as_number(value: Any, default: float = 0.0) -> float:
    """A number from JSON, or default for anything else (bools included)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def _as_int(value: Any, default: int = 0) -> int:
    """An int from JSON, or default for anything else (bools included)."""
    return int(_as_number(value, default))


def _as_enum(enum: type[StrEnum], value: Any, default: Any) -> Any:
    """The member of enum whose value is value, or default if there is none."""
    try:
        return enum(value)
    except ValueError:
        return default


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


@dataclass(frozen=True)
class RaceStart:
    """One race: its id, the seed both lava patterns use, and its difficulty."""

    race_id: str
    seed: int
    difficulty: Difficulty

    @classmethod
    def from_dict(cls, data: Any) -> "RaceStart | None":
        """A RaceStart from the snapshot's "start" object, or None if unusable."""
        data = _as_dict(data)
        race_id = data.get("id")
        difficulty = _as_enum(Difficulty, data.get("difficulty"), Difficulty.MID)
        if not isinstance(race_id, str) or not race_id:
            return None
        return cls(race_id, _as_int(data.get("seed")), difficulty)


def pose_from_dict(data: Any) -> PlayerPose | None:
    """A runner's pose from JSON, or None without a usable x position."""
    if not isinstance(data, dict) or _as_number(data.get("x"), -1.0) < 0:
        return None
    return PlayerPose(
        x=_as_number(data.get("x")),
        z=max(0.0, _as_number(data.get("z"))),
        crouching=data.get("crouching") is True,
        facing_right=data.get("facing_right") is not False,
        frame=max(0, _as_int(data.get("frame"))),
        visible=data.get("visible") is not False,
    )


@dataclass(frozen=True)
class Rival:
    """The other player's latest score, lives and runner in the current race."""

    score: int = 0
    lives: int = 0
    finished: bool = False
    connected: bool = True
    pose: PlayerPose | None = None

    @property
    def on_track(self) -> bool:
        """Still running: connected, and not out yet."""
        return self.connected and not self.finished

    @classmethod
    def from_dict(cls, data: Any) -> "Rival | None":
        """A Rival from the snapshot's "rival" object, or None if absent."""
        if not isinstance(data, dict):
            return None
        return cls(
            score=_as_int(data.get("score")),
            lives=_as_int(data.get("lives")),
            finished=data.get("finished") is True,
            connected=data.get("connected") is not False,
            pose=pose_from_dict(data.get("pose")),
        )


@dataclass(frozen=True)
class Lobby:
    """Everything the game needs to know about the two-player lobby."""

    role: LobbyRole = LobbyRole.NONE
    phase: LobbyPhase = LobbyPhase.IDLE
    code: str | None = None
    start: RaceStart | None = None
    rival: Rival | None = None
    outcome: RaceOutcome | None = None
    invite: InviteStatus = InviteStatus.NONE

    @property
    def can_ready_up(self) -> bool:
        """Both players are in and nobody is mid-race: READY UP works."""
        return self.phase in (
            LobbyPhase.READY,
            LobbyPhase.YOU_READY,
            LobbyPhase.RIVAL_READY,
        )

    @property
    def me_ready(self) -> bool:
        """This player has readied up for the next race."""
        return self.phase is LobbyPhase.YOU_READY

    @property
    def shared_code(self) -> str | None:
        """The join code this player can share: only a host has one."""
        return self.code if self.role is LobbyRole.HOST else None

    @property
    def rival_pose(self) -> PlayerPose | None:
        """Where the rival's runner is, while they're still in the race."""
        rival = self.rival
        return rival.pose if rival is not None and rival.on_track else None

    @classmethod
    def unavailable(cls) -> "Lobby":
        """The lobby when there's no web page to connect through."""
        return cls(phase=LobbyPhase.UNAVAILABLE)

    @classmethod
    def from_json(cls, text: str | None) -> "Lobby":
        """Parse the page's snapshot; None (nothing written) means unavailable."""
        if text is None:
            return cls.unavailable()
        try:
            data = _as_dict(json.loads(text))
        except ValueError:
            return cls()
        code = data.get("code")
        outcome = data.get("outcome")
        return cls(
            role=_as_enum(LobbyRole, data.get("role"), LobbyRole.NONE),
            phase=_as_enum(LobbyPhase, data.get("status"), LobbyPhase.IDLE),
            code=code if isinstance(code, str) and code else None,
            start=RaceStart.from_dict(data.get("start")),
            rival=Rival.from_dict(data.get("rival")),
            outcome=(None if outcome is None else _as_enum(RaceOutcome, outcome, None)),
            invite=_as_enum(InviteStatus, data.get("invite"), InviteStatus.NONE),
        )
