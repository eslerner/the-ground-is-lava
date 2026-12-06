"""Unit tests for keeping a game in step with the two-player lobby."""

import random

import pytest

from config.data_structs import Difficulty, LobbyPhase, PlayerCountMode
from entities.pose import PlayerPose
from network.lobby import RaceStart
from network.match import TwoPlayerMatch
from network.page_bridge import WebPageMessenger


def _race(race_id: str = "race-1", seed: int = 42) -> dict:
    return {"id": race_id, "seed": seed, "difficulty": "hard"}


@pytest.fixture(name="match")
def fixture_match(page) -> TwoPlayerMatch:
    """A match talking to the fake page, with its own lava generator."""
    return TwoPlayerMatch(WebPageMessenger(page), random.Random(0))


def test_refreshing_keeps_the_latest_lobby(page, match):
    """Each poll replaces the lobby with the page's latest snapshot."""
    page.set_lobby(status="waiting", role="host", code="ABC234")
    assert match.refresh_lobby_and_take_new_race() is None
    assert match.lobby.phase is LobbyPhase.WAITING


def test_race_left_over_from_before_a_reload_is_not_started(page, match):
    """A race already in the snapshot on the first poll is stale."""
    page.set_lobby(status="racing", start=_race())
    assert match.refresh_lobby_and_take_new_race() is None
    assert match.refresh_lobby_and_take_new_race() is None


def test_new_race_starts_once_and_seeds_the_lava(page, match):
    """A new race is returned once, and the lava follows its seed."""
    page.set_lobby(status="ready")
    match.refresh_lobby_and_take_new_race()
    page.set_lobby(status="racing", start=_race(seed=42))

    assert match.refresh_lobby_and_take_new_race() == RaceStart(
        "race-1", 42, Difficulty.HARD
    )
    assert match.lava_rng.random() == random.Random(42).random()
    assert (
        match.refresh_lobby_and_take_new_race() is None
    ), "The same race never starts twice"

    page.set_lobby(status="racing", start=_race("race-2", seed=7))
    assert match.refresh_lobby_and_take_new_race() == RaceStart(
        "race-2", 7, Difficulty.HARD
    )


def test_progress_is_only_sent_when_it_changes(page, match):
    """Same score and lives as last time: nothing is sent."""
    match.report_progress(1, 3)
    match.report_progress(1, 3)
    match.report_progress(2, 3)
    match.report_progress(2, 2)
    assert [(m["score"], m["lives"]) for m in page.posted] == [(1, 3), (2, 3), (2, 2)]


def test_a_new_race_resends_progress(page, match):
    """The first progress of a new race is always sent, even if it matches."""
    page.set_lobby(status="ready")
    match.refresh_lobby_and_take_new_race()
    match.report_progress(0, 3)
    page.set_lobby(status="racing", start=_race())
    match.refresh_lobby_and_take_new_race()
    match.report_progress(0, 3)
    assert len(page.posted) == 2


def test_choices_and_results_are_forwarded(page, match):
    """Mode changes, ready-ups, joins, invites and final scores go straight
    to the page.
    """
    match.send_player_count_mode(PlayerCountMode.SOLO)
    match.ready_up(True, Difficulty.MID)
    match.join_with_code("ABC234")
    match.copy_invite()
    match.report_game_over(30, Difficulty.EASY)
    assert [m["type"] for m in page.posted] == [
        "PLAYER_MODE",
        "READY",
        "JOIN",
        "COPY_INVITE",
        "GAME_OVER",
    ]


def _poses(page) -> list[float]:
    return [m["pose"]["x"] for m in page.posted if m["type"] == "POSE"]


def test_poses_are_sent_at_most_fifteen_times_a_second(page, match):
    """A moving runner's pose is sent every 1/15 s, not every frame."""
    for frame in range(8):
        match.report_pose(PlayerPose(x=float(frame)), 1 / 50)
    assert _poses(page) == [0.0, 4.0]


def test_a_still_runner_sends_nothing_new(page, match):
    """The same pose is never sent twice in a row."""
    for _ in range(30):
        match.report_pose(PlayerPose(x=5.0), 1 / 60)
    assert _poses(page) == [5.0]


def test_a_new_race_sends_the_first_pose_at_once(page, match):
    """Starting a race forgets the old pose and its timer."""
    page.set_lobby(status="ready")
    match.refresh_lobby_and_take_new_race()
    match.report_pose(PlayerPose(x=5.0), 0.0)
    page.set_lobby(status="racing", start=_race())
    match.refresh_lobby_and_take_new_race()
    match.report_pose(PlayerPose(x=5.0), 0.0)
    assert _poses(page) == [5.0, 5.0]
