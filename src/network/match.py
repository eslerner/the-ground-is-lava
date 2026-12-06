"""Keeps one game in step with the two-player lobby."""

import random

from config.data_structs import Difficulty, PlayerCountMode
from entities.pose import PlayerPose
from network.change_filter import ThrottledChangeDetector
from network.lobby import LobbySnapshot, RaceStart
from network.page_bridge import WebPageMessenger


class TwoPlayerMatch:
    """Reads the lobby each frame and reports this player's side of a race.

    A new race seeds the lava's random generator with the race's seed, so both
    players face the same lava. Progress is only sent when it changes, and the
    runner's pose at most pose_interval apart (15 times a second by default).
    """

    def __init__(
        self,
        bridge: WebPageMessenger,
        lava_rng: random.Random,
        pose_interval: float = 1 / 15,
    ) -> None:
        self.bridge = bridge
        self.lava_rng = lava_rng
        self.lobby = LobbySnapshot()
        self._seen_race: str | None = None
        self._polled = False
        self._progress = ThrottledChangeDetector()
        self._pose = ThrottledChangeDetector(pose_interval)

    def refresh_lobby_and_take_new_race(self) -> RaceStart | None:
        """Refresh the lobby; return a race that has just been started.

        A race already in the snapshot on the very first poll is left over from
        before the game (re)loaded, so it is never started.
        """
        self.lobby = self.bridge.read_lobby()
        start = self.lobby.start
        first_poll, self._polled = not self._polled, True
        if start is None or start.race_id == self._seen_race:
            return None
        self._seen_race = start.race_id
        if first_poll:
            return None
        self.lava_rng.seed(start.seed)
        self._progress.forget_last_value()
        self._pose.forget_last_value()
        return start

    def send_player_count_mode(self, mode: PlayerCountMode) -> None:
        """Tell the page the player switched between 1 and 2 players."""
        self.bridge.send_player_count_mode(mode)

    def ready_up(self, ready: bool, difficulty: Difficulty) -> None:
        """Ready up or not; the host starts the race once both are ready."""
        self.bridge.ready_up(ready, difficulty)

    def report_progress(self, score: int, lives: int) -> None:
        """Send this player's score and lives, if they changed since last time."""
        if self._progress.should_send((score, lives)):
            self.bridge.report_progress(score, lives)

    def report_pose(self, pose: PlayerPose, dt: float) -> None:
        """Send where this player's runner is, so the rival can watch it."""
        if self._pose.should_send(pose, dt):
            self.bridge.report_pose(pose)

    def join_with_code(self, code: str) -> None:
        """Join the game a friend is hosting under this code."""
        self.bridge.join_with_code(code)

    def copy_invite(self) -> None:
        """Ask the page to copy an invite link for this lobby's code."""
        self.bridge.copy_invite()

    def report_game_over(self, score: int, difficulty: Difficulty) -> None:
        """Send the final score (used for high scores and the race result)."""
        self.bridge.report_game_over(score, difficulty)
