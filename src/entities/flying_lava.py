"""Flying lava: winged lava at head height that the player crouches under.

Desktop only (phones can't crouch). A FlyerLane also coordinates the ground
lanes so a flyer and ground lava are never on screen together: the player can
always crouch under one and jump the other, but never needs to do both at once.
"""

import random
from dataclasses import dataclass, replace

import pygame

from config.configs import FlyingLavaConfig, PlayerConfig
from config.data_structs import Difficulty, Direction, FlyerPhase
from entities.lava import LanePath, Lava, LavaLane, create_lanes
from entities.sprites import LavaSprites


@dataclass
class Airspace:
    """Progress through the flyer cycle (see FlyerPhase).

    clear_time counts how long the screen has been free of whichever hazard is
    giving way: ground lava while WAITING, the flyer while in COOLDOWN.
    next_flyer_in counts down to the next flyer while in GROUND.
    """

    phase: FlyerPhase = FlyerPhase.GROUND
    clear_time: float = 0.0
    next_flyer_in: float = 0.0

    def enter(self, phase: FlyerPhase) -> None:
        """Move to a phase and start its clear-time count from zero."""
        self.phase = phase
        self.clear_time = 0.0


def flight_altitude(player_config: PlayerConfig) -> int:
    """Bottom edge of flying lava: midway between crouching and standing heads.

    Low enough to hit a standing (or jumping) player, high enough to miss a
    crouching one, with the same margin either way.
    """
    feet_y = player_config.spawn_pos.y + player_config.radius
    head_band = (player_config.standing_height + player_config.crouching_height) / 2
    return round(feet_y - head_band)


class FlyerLane:
    """Sends flying lava across, one at a time, from a random side.

    sky is the flight path (its direction is ignored: each flyer picks a side).
    Works like a LavaLane (update, check_collision, reset, set_difficulty,
    draw) so the game loop treats it as one more lane. It must be updated
    before the ground lanes so a hold takes effect the same frame.
    """

    def __init__(
        self,
        sky: LanePath,
        presets: dict[Difficulty, FlyingLavaConfig],
        ground_lanes: list[LavaLane],
        rng: random.Random,
    ):
        self.presets = presets
        self.config = presets[Difficulty.MID]
        self.ground_lanes = ground_lanes
        self.rng = rng
        self.routes = self._build_routes(sky)
        self.flyers: list[Lava] = []
        self.airspace = Airspace()
        self.reset()

    def set_difficulty(self, difficulty: Difficulty) -> None:
        """Switch to a difficulty's flyer settings and start over."""
        previous = self.config.lava_type
        self.config = self.presets[difficulty]
        if self.config.lava_type != previous:
            self.routes = self._build_routes(self.sky)
        self.reset()

    def reset(self) -> None:
        """Clear the sky, release the ground lanes, and restart the countdown."""
        self.flyers.clear()
        self.airspace.enter(FlyerPhase.GROUND)
        self._hold_ground(False)
        self.airspace.next_flyer_in = self.config.spawn_delay + self._gap()

    def spawn(self) -> Lava:
        """Launch a flyer from a random side."""
        direction = self.rng.choice(list(Direction))
        path, frames = self.routes[direction]
        lava_type = self.config.lava_type
        speed = self.ground_lanes[0].config.speed
        flyer = Lava(lava_type, frames, path.spawn_rect(lava_type), direction * speed)
        self.flyers.append(flyer)
        return flyer

    def update(self, dt: float, player) -> None:
        """Move flyers and step the cycle. Freezes while the player is hurt."""
        if player.hurt_state.is_hurt:
            return
        if player.is_mobile:
            # Phones can't crouch, so no flyers (even if mobile mode starts mid-game).
            if self.flyers or self.airspace.phase != FlyerPhase.GROUND:
                self.reset()
            return

        for flyer in self.flyers:
            flyer.update(dt)
        width = self.sky.screen_width
        self.flyers = [f for f in self.flyers if not f.is_off_screen(width)]

        airspace = self.airspace
        if airspace.phase == FlyerPhase.GROUND:
            airspace.next_flyer_in -= dt
            if airspace.next_flyer_in <= 0:
                airspace.enter(FlyerPhase.WAITING)
                self._hold_ground(True)
        elif airspace.phase == FlyerPhase.WAITING:
            ground_busy = any(lane.lavas for lane in self.ground_lanes)
            airspace.clear_time = 0.0 if ground_busy else airspace.clear_time + dt
            if airspace.clear_time >= self.config.clear_gap:
                self.spawn()
                airspace.enter(FlyerPhase.FLYING)
        elif airspace.phase == FlyerPhase.FLYING:
            if not self.flyers:
                airspace.enter(FlyerPhase.COOLDOWN)
        else:  # COOLDOWN
            airspace.clear_time += dt
            if airspace.clear_time >= self.config.clear_gap:
                airspace.enter(FlyerPhase.GROUND)
                self._hold_ground(False)
                airspace.next_flyer_in = self._gap()

    def check_collision(self, player) -> bool:
        """Return True if a flyer hits the player."""
        return any(flyer.check_collision(player) for flyer in self.flyers)

    def draw(self, screen) -> None:
        """Draw every flyer."""
        for flyer in self.flyers:
            flyer.draw(screen)

    def _gap(self) -> float:
        return self.rng.uniform(self.config.min_gap, self.config.max_gap)

    def _hold_ground(self, hold: bool) -> None:
        for lane in self.ground_lanes:
            lane.hold_spawns = hold

    @property
    def drawn_over_player(self) -> bool:
        """Flying lava passes in front of the player."""
        return True

    @property
    def sky(self) -> LanePath:
        """The flight path (left-to-right copy)."""
        return self.routes[Direction.LEFT_TO_RIGHT][0]

    def _build_routes(
        self, sky: LanePath
    ) -> dict[Direction, tuple[LanePath, list[pygame.Surface]]]:
        """Each direction's flight path and (mirrored as needed) frames."""
        raw = LavaSprites.load_raw()
        lava_type = self.config.lava_type
        size = (lava_type.width, lava_type.height)
        routes = {}
        for direction in Direction:
            frames = LavaSprites.build_flyer(
                raw,
                size,
                tint=lava_type.tint or (255, 255, 255),
                flip=direction == Direction.RIGHT_TO_LEFT,
            ).frames
            routes[direction] = (replace(sky, direction=direction), frames)
        return routes


def create_hazards(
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
    ground = create_lanes(screen_width, ground_y, config, rng)
    presets = {d: FlyingLavaConfig.from_dict(config, d) for d in Difficulty}
    sky = LanePath(
        screen_width,
        flight_altitude(player_config),
        Direction.LEFT_TO_RIGHT,
        grows_up=True,
    )
    return [FlyerLane(sky, presets, ground, rng), *ground]
