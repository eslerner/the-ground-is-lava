"""Flying lava: flying characters at head height that the player crouches under.

Desktop only (phones can't crouch). A FlyingLavaLane also coordinates the ground
lanes so a flyer and ground lava are never on screen together: the player can
always crouch under one and jump the other, but never needs to do both at once.
"""

import random
from dataclasses import dataclass

from config.configs import FlyingLavaConfig, PlayerConfig
from config.data_structs import Difficulty, FlyingLavaPhase, TravelDirection
from entities.lava import (
    GroundLavaLane,
    LavaCharacter,
    LavaCharacterSpawner,
    LavaHazardLane,
    LavaLanePath,
    LavaTypeRotation,
    create_ground_lava_lanes,
)


@dataclass
class FlyingLavaCycle:
    """Progress through the flyer cycle (see FlyingLavaPhase).

    clear_time counts how long the screen has been free of whichever hazard is
    giving way: ground lava while WAITING, the flyer while in COOLDOWN.
    next_flyer_in counts down to the next flyer while in GROUND.
    """

    phase: FlyingLavaPhase = FlyingLavaPhase.GROUND
    clear_time: float = 0.0
    next_flyer_in: float = 0.0

    def enter_phase(self, phase: FlyingLavaPhase) -> None:
        """Move to a phase and start its clear-time count from zero."""
        self.phase = phase
        self.clear_time = 0.0


def flying_lava_bottom_y(player_config: PlayerConfig) -> int:
    """Bottom edge of flying lava: midway between crouching and standing heads.

    Low enough to hit a standing (or jumping) player, high enough to miss a
    crouching one, with the same margin either way.
    """
    feet_y = player_config.spawn_pos.y + player_config.radius
    head_band = (player_config.standing_height + player_config.crouching_height) / 2
    return round(feet_y - head_band)


class FlyingLavaLane(LavaHazardLane):
    """Sends flying characters across, one at a time, from a random side.

    Flyers take the configured flying types in turn, so each one looks
    different from the last. sky is the flight path (its direction is
    ignored: each flyer picks a side). It must be updated before the ground
    lanes so pausing their spawns takes effect the same frame.
    """

    def __init__(
        self,
        sky: LavaLanePath,
        presets: dict[Difficulty, FlyingLavaConfig],
        ground_lanes: list[GroundLavaLane],
        rng: random.Random,
    ):
        self.presets = presets
        self.config = presets[Difficulty.MID]
        self.ground_lanes = ground_lanes
        self.rng = rng
        self.spawner = LavaCharacterSpawner(sky, LavaTypeRotation(self.config.types))
        self.flyers: list[LavaCharacter] = []
        self.flyer_cycle = FlyingLavaCycle()
        self.clear_and_restart()

    def set_difficulty(self, difficulty: Difficulty) -> None:
        """Switch to a difficulty's flyer settings and start over."""
        self.config = self.presets[difficulty]
        self.type_rotation.switch_to_types(self.config.types)
        self.clear_and_restart()

    def clear_and_restart(self) -> None:
        """Clear the sky, release the ground lanes, and restart the countdown."""
        self.flyers.clear()
        self.flyer_cycle.enter_phase(FlyingLavaPhase.GROUND)
        self._pause_ground_lava_spawning(False)
        self.flyer_cycle.next_flyer_in = (
            self.config.spawn_delay + self._random_gap_before_next_flyer()
        )

    def launch_flyer(self) -> LavaCharacter:
        """Launch the next flying character from a random side and speed.

        Flyers cross one at a time, so any speed in the ground lava's range
        is safe.
        """
        direction = self.rng.choice(list(TravelDirection))
        speed = self.ground_lanes[0].speed_picker.pick_random_speed()
        flyer = self.spawner.spawn_next_character(speed, direction)
        self.flyers.append(flyer)
        return flyer

    def update(self, dt: float, player) -> None:
        """Move flyers and step the cycle. Freezes while the player is hurt."""
        if player.hurt_state.is_hurt:
            return
        if player.is_mobile:
            # Phones can't crouch, so no flyers (even if mobile mode starts mid-game).
            if self.flyers or self.flyer_cycle.phase != FlyingLavaPhase.GROUND:
                self.clear_and_restart()
            return

        self.flyers = self.move_and_keep_on_screen(
            self.flyers, dt, self.flight_path.screen_width
        )

        flyer_cycle = self.flyer_cycle
        if flyer_cycle.phase == FlyingLavaPhase.GROUND:
            flyer_cycle.next_flyer_in -= dt
            if flyer_cycle.next_flyer_in <= 0:
                flyer_cycle.enter_phase(FlyingLavaPhase.WAITING)
                self._pause_ground_lava_spawning(True)
        elif flyer_cycle.phase == FlyingLavaPhase.WAITING:
            ground_busy = any(lane.lavas for lane in self.ground_lanes)
            flyer_cycle.clear_time = 0.0 if ground_busy else flyer_cycle.clear_time + dt
            if flyer_cycle.clear_time >= self.config.clear_gap:
                self.launch_flyer()
                flyer_cycle.enter_phase(FlyingLavaPhase.FLYING)
        elif flyer_cycle.phase == FlyingLavaPhase.FLYING:
            if not self.flyers:
                flyer_cycle.enter_phase(FlyingLavaPhase.COOLDOWN)
        else:  # COOLDOWN
            flyer_cycle.clear_time += dt
            if flyer_cycle.clear_time >= self.config.clear_gap:
                flyer_cycle.enter_phase(FlyingLavaPhase.GROUND)
                self._pause_ground_lava_spawning(False)
                flyer_cycle.next_flyer_in = self._random_gap_before_next_flyer()

    def _random_gap_before_next_flyer(self) -> float:
        return self.rng.uniform(self.config.min_gap, self.config.max_gap)

    def _pause_ground_lava_spawning(self, hold: bool) -> None:
        for lane in self.ground_lanes:
            lane.spawns_paused = hold

    @property
    def on_screen_characters(self) -> list[LavaCharacter]:
        """The flyers currently crossing the sky."""
        return self.flyers

    @property
    def is_drawn_in_front_of_player(self) -> bool:
        """Flying lava passes in front of the player."""
        return True

    @property
    def flight_path(self) -> LavaLanePath:
        """The flight path (its direction is ignored: each flyer picks a side)."""
        return self.spawner.path

    @property
    def type_rotation(self) -> LavaTypeRotation:
        """The flying characters, taken in turn."""
        return self.spawner.type_rotation


def create_all_lava_lanes(
    screen_width: int,
    ground_y: float,
    player_config: PlayerConfig,
    config: dict,
    rng: random.Random | None = None,
) -> list[LavaHazardLane]:
    """Every hazard lane for a game: the flyer lane first, then the ground lanes.

    The flyer lane comes first because it decides, each frame, whether the
    ground lanes may spawn. Lanes start on MID; starting a game calls
    set_difficulty on each.
    """
    rng = rng or random.Random()
    ground = create_ground_lava_lanes(screen_width, ground_y, config, rng)
    presets = {d: FlyingLavaConfig.from_dict(config, d) for d in Difficulty}
    sky = LavaLanePath(
        screen_width,
        flying_lava_bottom_y(player_config),
        TravelDirection.LEFT_TO_RIGHT,
        grows_up=True,
    )
    return [FlyingLavaLane(sky, presets, ground, rng), *ground]
