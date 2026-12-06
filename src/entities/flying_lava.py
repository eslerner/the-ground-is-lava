"""Flying lava: winged lava at head height that the player crouches under.

Desktop only (phones can't crouch). A FlyingLavaLane also coordinates the ground
lanes so a flyer and ground lava are never on screen together: the player can
always crouch under one and jump the other, but never needs to do both at once.
"""

import random
from dataclasses import dataclass, replace

import pygame

from config.configs import FlyingLavaConfig, PlayerConfig
from config.data_structs import Difficulty, FlyingLavaPhase, TravelDirection
from entities.lava import (
    GroundLavaLane,
    LavaCharacter,
    LavaLanePath,
    create_ground_lava_lanes,
)
from entities.sprites import LavaSpriteFrames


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


class FlyingLavaLane:
    """Sends flying lava across, one at a time, from a random side.

    sky is the flight path (its direction is ignored: each flyer picks a side).
    Works like a GroundLavaLane (update, hits_player, clear_and_restart, set_difficulty,
    draw) so the game loop treats it as one more lane. It must be updated
    before the ground lanes so a hold takes effect the same frame.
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
        self.routes = self._build_flight_paths_and_frames(sky)
        self.flyers: list[LavaCharacter] = []
        self.airspace = FlyingLavaCycle()
        self.clear_and_restart()

    def set_difficulty(self, difficulty: Difficulty) -> None:
        """Switch to a difficulty's flyer settings and start over."""
        previous = self.config.as_lava_character_type
        self.config = self.presets[difficulty]
        if self.config.as_lava_character_type != previous:
            self.routes = self._build_flight_paths_and_frames(self.flight_path)
        self.clear_and_restart()

    def clear_and_restart(self) -> None:
        """Clear the sky, release the ground lanes, and restart the countdown."""
        self.flyers.clear()
        self.airspace.enter_phase(FlyingLavaPhase.GROUND)
        self._pause_ground_lava_spawning(False)
        self.airspace.next_flyer_in = (
            self.config.spawn_delay + self._random_gap_before_next_flyer()
        )

    def launch_flyer(self) -> LavaCharacter:
        """Launch a flyer from a random side."""
        direction = self.rng.choice(list(TravelDirection))
        path, frames = self.routes[direction]
        lava_type = self.config.as_lava_character_type
        speed = self.ground_lanes[0].config.speed
        flyer = LavaCharacter(
            lava_type, frames, path.offscreen_spawn_rect(lava_type), direction * speed
        )
        self.flyers.append(flyer)
        return flyer

    def update(self, dt: float, player) -> None:
        """Move flyers and step the cycle. Freezes while the player is hurt."""
        if player.hurt_state.is_hurt:
            return
        if player.is_mobile:
            # Phones can't crouch, so no flyers (even if mobile mode starts mid-game).
            if self.flyers or self.airspace.phase != FlyingLavaPhase.GROUND:
                self.clear_and_restart()
            return

        for flyer in self.flyers:
            flyer.update(dt)
        width = self.flight_path.screen_width
        self.flyers = [f for f in self.flyers if not f.has_fully_left_screen(width)]

        airspace = self.airspace
        if airspace.phase == FlyingLavaPhase.GROUND:
            airspace.next_flyer_in -= dt
            if airspace.next_flyer_in <= 0:
                airspace.enter_phase(FlyingLavaPhase.WAITING)
                self._pause_ground_lava_spawning(True)
        elif airspace.phase == FlyingLavaPhase.WAITING:
            ground_busy = any(lane.lavas for lane in self.ground_lanes)
            airspace.clear_time = 0.0 if ground_busy else airspace.clear_time + dt
            if airspace.clear_time >= self.config.clear_gap:
                self.launch_flyer()
                airspace.enter_phase(FlyingLavaPhase.FLYING)
        elif airspace.phase == FlyingLavaPhase.FLYING:
            if not self.flyers:
                airspace.enter_phase(FlyingLavaPhase.COOLDOWN)
        else:  # COOLDOWN
            airspace.clear_time += dt
            if airspace.clear_time >= self.config.clear_gap:
                airspace.enter_phase(FlyingLavaPhase.GROUND)
                self._pause_ground_lava_spawning(False)
                airspace.next_flyer_in = self._random_gap_before_next_flyer()

    def hits_player(self, player) -> bool:
        """Return True if a flyer hits the player."""
        return any(flyer.hits_player(player) for flyer in self.flyers)

    def draw(self, screen) -> None:
        """Draw every flyer."""
        for flyer in self.flyers:
            flyer.draw(screen)

    def _random_gap_before_next_flyer(self) -> float:
        return self.rng.uniform(self.config.min_gap, self.config.max_gap)

    def _pause_ground_lava_spawning(self, hold: bool) -> None:
        for lane in self.ground_lanes:
            lane.spawns_paused = hold

    @property
    def is_drawn_in_front_of_player(self) -> bool:
        """Flying lava passes in front of the player."""
        return True

    @property
    def flight_path(self) -> LavaLanePath:
        """The flight path (left-to-right copy)."""
        return self.routes[TravelDirection.LEFT_TO_RIGHT][0]

    def _build_flight_paths_and_frames(
        self, sky: LavaLanePath
    ) -> dict[TravelDirection, tuple[LavaLanePath, list[pygame.Surface]]]:
        """Each direction's flight path and (mirrored as needed) frames."""
        raw = LavaSpriteFrames.load_unscaled_frames()
        lava_type = self.config.as_lava_character_type
        size = (lava_type.width, lava_type.height)
        routes = {}
        for direction in TravelDirection:
            frames = LavaSpriteFrames.build_flying_lava_frames(
                raw,
                size,
                tint=lava_type.tint or (255, 255, 255),
                flip=direction == TravelDirection.RIGHT_TO_LEFT,
            ).frames
            routes[direction] = (replace(sky, direction=direction), frames)
        return routes


def create_all_lava_lanes(
    screen_width: int,
    ground_y: float,
    player_config: PlayerConfig,
    config: dict,
    rng: random.Random | None = None,
) -> list:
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
