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
    InviteLinkCopyStatus,
    LobbyPhase,
    LobbyRole,
    RaceOutcome,
)
from entities.pose import PlayerPose


def _json_number_or_default(value: Any, default: float = 0.0) -> float:
    """A number from JSON, or default for anything else (bools included)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def _json_int_or_default(value: Any, default: int = 0) -> int:
    """An int from JSON, or default for anything else (bools included)."""
    return int(_json_number_or_default(value, default))


def _json_enum_or_default(enum: type[StrEnum], value: Any, default: Any) -> Any:
    """The member of enum whose value is value, or default if there is none."""
    try:
        return enum(value)
    except ValueError:
        return default


def _json_object_or_empty(value: Any) -> dict:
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
        data = _json_object_or_empty(data)
        race_id = data.get("id")
        difficulty = _json_enum_or_default(
            Difficulty, data.get("difficulty"), Difficulty.MID
        )
        if not isinstance(race_id, str) or not race_id:
            return None
        return cls(race_id, _json_int_or_default(data.get("seed")), difficulty)


def parse_player_pose_json(data: Any) -> PlayerPose | None:
    """A runner's pose from JSON, or None without a usable x position."""
    if not isinstance(data, dict) or _json_number_or_default(data.get("x"), -1.0) < 0:
        return None
    return PlayerPose(
        x=_json_number_or_default(data.get("x")),
        z=max(0.0, _json_number_or_default(data.get("z"))),
        crouching=data.get("crouching") is True,
        facing_right=data.get("facing_right") is not False,
        frame=max(0, _json_int_or_default(data.get("frame"))),
        visible=data.get("visible") is not False,
    )


@dataclass(frozen=True)
class RivalProgress:
    """The other player's latest score, lives and runner in the current race."""

    score: int = 0
    lives: int = 0
    finished: bool = False
    connected: bool = True
    pose: PlayerPose | None = None

    @property
    def is_still_racing(self) -> bool:
        """Still running: connected, and not out yet."""
        return self.connected and not self.finished

    @classmethod
    def from_dict(cls, data: Any) -> "RivalProgress | None":
        """A Rival from the snapshot's "rival" object, or None if absent."""
        if not isinstance(data, dict):
            return None
        return cls(
            score=_json_int_or_default(data.get("score")),
            lives=_json_int_or_default(data.get("lives")),
            finished=data.get("finished") is True,
            connected=data.get("connected") is not False,
            pose=parse_player_pose_json(data.get("pose")),
        )


@dataclass(frozen=True)
class LobbySnapshot:
    """Everything the game needs to know about the two-player lobby."""

    role: LobbyRole = LobbyRole.NONE
    phase: LobbyPhase = LobbyPhase.IDLE
    code: str | None = None
    start: RaceStart | None = None
    rival: RivalProgress | None = None
    outcome: RaceOutcome | None = None
    invite: InviteLinkCopyStatus = InviteLinkCopyStatus.NONE

    @property
    def can_ready_up(self) -> bool:
        """Both players are in and nobody is mid-race: READY UP works."""
        return self.phase in (
            LobbyPhase.READY,
            LobbyPhase.YOU_READY,
            LobbyPhase.RIVAL_READY,
        )

    @property
    def is_this_player_ready(self) -> bool:
        """This player has readied up for the next race."""
        return self.phase is LobbyPhase.YOU_READY

    @property
    def shareable_join_code(self) -> str | None:
        """The join code this player can share: only a host has one."""
        return self.code if self.role is LobbyRole.HOST else None

    @property
    def racing_rival_pose(self) -> PlayerPose | None:
        """Where the rival's runner is, while they're still in the race."""
        rival = self.rival
        return rival.pose if rival is not None and rival.is_still_racing else None

    @classmethod
    def unavailable_without_web_page(cls) -> "LobbySnapshot":
        """The lobby when there's no web page to connect through."""
        return cls(phase=LobbyPhase.UNAVAILABLE)

    @classmethod
    def from_json(cls, text: str | None) -> "LobbySnapshot":
        """Parse the page's snapshot; None (nothing written) means unavailable."""
        if text is None:
            return cls.unavailable_without_web_page()
        try:
            data = _json_object_or_empty(json.loads(text))
        except ValueError:
            return cls()
        code = data.get("code")
        outcome = data.get("outcome")
        return cls(
            role=_json_enum_or_default(LobbyRole, data.get("role"), LobbyRole.NONE),
            phase=_json_enum_or_default(
                LobbyPhase, data.get("status"), LobbyPhase.IDLE
            ),
            code=code if isinstance(code, str) and code else None,
            start=RaceStart.from_dict(data.get("start")),
            rival=RivalProgress.from_dict(data.get("rival")),
            outcome=(
                None
                if outcome is None
                else _json_enum_or_default(RaceOutcome, outcome, None)
            ),
            invite=_json_enum_or_default(
                InviteLinkCopyStatus, data.get("invite"), InviteLinkCopyStatus.NONE
            ),
        )
