"""Unit tests for reading the page's two-player lobby snapshot."""

import json

import pytest

from config.data_structs import (
    Difficulty,
    InviteLinkCopyStatus,
    LobbyPhase,
    LobbyRole,
    RaceOutcome,
)
from entities.pose import PlayerPose
from network.lobby import (
    LobbySnapshot,
    RaceStart,
    RivalProgress,
    parse_player_pose_json,
)


def test_nothing_stored_means_two_players_is_unavailable():
    """No snapshot at all: there's no web page (desktop run)."""
    lobby = LobbySnapshot.from_json(None)
    assert lobby.phase is LobbyPhase.UNAVAILABLE
    assert not lobby.can_ready_up


@pytest.mark.parametrize("text", ["not json", "[1, 2]", '"text"', "null"])
def test_broken_snapshots_fall_back_to_an_idle_lobby(text):
    """Garbage never crashes the game: it reads as an empty, idle lobby."""
    assert LobbySnapshot.from_json(text) == LobbySnapshot()


def test_full_snapshot_is_read():
    """Every field the page writes is picked up."""
    lobby = LobbySnapshot.from_json(
        json.dumps(
            {
                "role": "host",
                "status": "ready",
                "code": "ABC234",
                "start": {"id": "race-1", "seed": 99, "difficulty": "hard"},
                "rival": {
                    "score": 12,
                    "lives": 2,
                    "finished": False,
                    "connected": True,
                    "pose": {"x": 300, "z": 12.5, "crouching": True, "frame": 2},
                },
                "outcome": "won",
                "invite": "copied",
                "extra": "ignored",
            }
        )
    )
    assert lobby == LobbySnapshot(
        role=LobbyRole.HOST,
        phase=LobbyPhase.READY,
        code="ABC234",
        start=RaceStart("race-1", 99, Difficulty.HARD),
        rival=RivalProgress(
            score=12,
            lives=2,
            finished=False,
            connected=True,
            pose=PlayerPose(x=300.0, z=12.5, crouching=True, frame=2),
        ),
        outcome=RaceOutcome.WON,
        invite=InviteLinkCopyStatus.COPIED,
    )
    assert lobby.can_ready_up


def test_bad_fields_fall_back_to_defaults():
    """Unknown enum values, wrong types and empty strings use safe defaults."""
    lobby = LobbySnapshot.from_json(
        json.dumps(
            {
                "role": "referee",
                "status": "dancing",
                "code": "",
                "start": {"id": "", "seed": 1},
                "rival": "nope",
                "outcome": "draw?",
                "invite": "maybe",
            }
        )
    )
    assert lobby == LobbySnapshot()


def test_race_start_defaults():
    """A race with a bad seed or difficulty still starts, at seed 0 on MID."""
    assert RaceStart.from_dict({"id": "r", "seed": True, "difficulty": "x"}) == (
        RaceStart("r", 0, Difficulty.MID)
    )
    assert RaceStart.from_dict({"id": "r", "seed": 7.9}).seed == 7
    assert RaceStart.from_dict(None) is None
    assert RaceStart.from_dict({"id": 5}) is None


def test_rival_defaults():
    """Missing rival fields mean a connected rival with nothing scored yet."""
    assert RivalProgress.from_dict({}) == RivalProgress(
        0, 0, finished=False, connected=True
    )
    assert RivalProgress.from_dict({"score": "9", "connected": False}) == RivalProgress(
        connected=False
    )
    assert RivalProgress.from_dict(None) is None


@pytest.mark.parametrize("phase", list(LobbyPhase))
def test_ready_up_needs_both_players_in_and_nobody_racing(phase):
    """READY UP works while both are in the lobby, whoever has readied up."""
    assert LobbySnapshot(phase=phase).can_ready_up == (
        phase in (LobbyPhase.READY, LobbyPhase.YOU_READY, LobbyPhase.RIVAL_READY)
    )


@pytest.mark.parametrize("phase", list(LobbyPhase))
def test_only_you_ready_means_this_player_is_ready(phase):
    """The READY! label shows only once this player has readied up."""
    assert LobbySnapshot(phase=phase).is_this_player_ready == (
        phase is LobbyPhase.YOU_READY
    )


@pytest.mark.parametrize("data", [None, "x", {}, {"x": -5}, {"x": True}, {"x": "10"}])
def test_unusable_poses_are_dropped(data):
    """A pose needs a real, on-screen x position."""
    assert parse_player_pose_json(data) is None


def test_pose_fields_are_cleaned_up():
    """Negative jumps and frames are clamped; odd flags fall back to defaults."""
    pose = parse_player_pose_json(
        {"x": 5, "z": -3, "frame": -1, "facing_right": "no", "visible": 0}
    )
    assert pose == PlayerPose(x=5.0, z=0.0, frame=0, facing_right=True, visible=True)


def test_only_a_host_shares_a_code():
    """A guest knows the code they used, but has none to share."""
    assert (
        LobbySnapshot(role=LobbyRole.HOST, code="ABC234").shareable_join_code
        == "ABC234"
    )
    assert (
        LobbySnapshot(role=LobbyRole.GUEST, code="ABC234").shareable_join_code is None
    )


@pytest.mark.parametrize(
    ("rival", "shown"),
    [
        (None, False),
        (RivalProgress(pose=None), False),
        (RivalProgress(pose=PlayerPose(x=1.0)), True),
        (RivalProgress(pose=PlayerPose(x=1.0), finished=True), False),
        (RivalProgress(pose=PlayerPose(x=1.0), connected=False), False),
    ],
)
def test_rival_pose_only_while_they_are_running(rival, shown):
    """The ghost shows only while the rival is still in the race."""
    pose = LobbySnapshot(rival=rival).racing_rival_pose
    assert (pose is not None) == shown
