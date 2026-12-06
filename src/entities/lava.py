"""Module for the moving lava hazards."""

import random
from dataclasses import dataclass

import pygame

from config.configs import LavaConfig, LavaType
from config.data_structs import Difficulty, Direction
from entities.sprites import LavaSprites


class LavaAnimation:
    """Cycles through a lava character's bouncy animation frames."""

    def __init__(self, frames: list[pygame.Surface], frame_duration: float = 0.1):
        self.frames = frames
        self.frame_index = 0
        self.timer = 0.0
        self.frame_duration = frame_duration

    def update(self, dt: float):
        """Advance to the next frame once the frame duration has elapsed."""
        self.timer += dt
        if self.timer >= self.frame_duration:
            self.timer -= self.frame_duration
            self.frame_index = (self.frame_index + 1) % len(self.frames)

    def get_current_frame(self) -> pygame.Surface:
        """Return the active animation frame."""
        return self.frames[self.frame_index]


class LavaCatalog:
    """The lava types in play, cycled in order so neighbours never look alike.

    One catalog is shared by every lane, so consecutive spawns on either side
    take consecutive types. Frames are built once per type and direction, and
    kept when the difficulty changes which types are in play.
    """

    def __init__(self, types: tuple[LavaType, ...]):
        self._raw_frames = LavaSprites.load_raw()
        self._frames: dict[tuple[LavaType, bool], list[pygame.Surface]] = {}
        self.types: tuple[LavaType, ...] = ()
        self.next_index = 0
        self.use_types(types)

    def use_types(self, types: tuple[LavaType, ...]):
        """Switch the types in play and restart the cycle from the first."""
        if not types:
            raise ValueError("LavaCatalog needs at least one lava type")
        self.types = types
        self.next_index = 0

    def next_type(self) -> int:
        """Return the index of the next type in the cycle and advance it."""
        index = self.next_index
        self.next_index = (self.next_index + 1) % len(self.types)
        return index

    def frames_for(self, index: int, flip: bool) -> list[pygame.Surface]:
        """Return (building on first use) the frames for a type and facing."""
        lava_type = self.types[index]
        key = (lava_type, flip)
        if key not in self._frames:
            self._frames[key] = LavaSprites.build(
                self._raw_frames,
                (lava_type.width, lava_type.height),
                tint=lava_type.tint,
                flip=flip,
            ).frames
        return self._frames[key]


class Lava:
    """A single lava character crossing the screen in one direction."""

    def __init__(
        self,
        lava_type: LavaType,
        frames: list[pygame.Surface],
        rect: pygame.Rect,
        velocity: float,
    ):
        """velocity is in pixels/second: positive moves right, negative left."""
        self.lava_type = lava_type
        self.rect = rect
        self.x = float(rect.x)
        self.velocity = velocity
        self.anim = LavaAnimation(frames)

    @property
    def direction(self) -> Direction:
        """Travel direction, from the sign of the velocity."""
        return (
            Direction.LEFT_TO_RIGHT if self.velocity >= 0 else Direction.RIGHT_TO_LEFT
        )

    @property
    def speed(self) -> float:
        """Speed in pixels/second regardless of direction."""
        return abs(self.velocity)

    def update(self, dt: float):
        """Move along the lane and animate."""
        self.x += self.velocity * dt
        self.rect.x = int(self.x)
        self.anim.update(dt)

    def is_off_screen(self, screen_width: int) -> bool:
        """Return True once fully past the exit edge for this direction."""
        if self.direction == Direction.LEFT_TO_RIGHT:
            return self.x > screen_width
        return self.x + self.rect.width < 0

    def check_collision(self, player) -> bool:
        """Check if the player hits this lava."""
        if player.hurt_state.is_hurt:
            return False

        return player.hitbox().colliderect(self.rect)

    def draw(self, screen):
        """Draw the current animation frame."""
        screen.blit(self.anim.get_current_frame(), self.rect)


@dataclass(frozen=True)
class LanePath:
    """Where a lane runs: direction of travel and the edge its lava sits on.

    anchor_y is the lane's fixed edge. When grows_up is True lava stands on it
    (bottom = anchor_y, taller lava reaches higher); otherwise lava hangs from
    it (top = anchor_y, taller lava reaches lower).
    """

    screen_width: int
    anchor_y: int
    direction: Direction
    grows_up: bool

    def spawn_rect(self, lava_type: LavaType) -> pygame.Rect:
        """Rect for a new lava of this type, just off-screen on the entry side."""
        rect = pygame.Rect(0, 0, lava_type.width, lava_type.height)
        if self.grows_up:
            rect.bottom = self.anchor_y
        else:
            rect.top = self.anchor_y
        if self.direction == Direction.LEFT_TO_RIGHT:
            rect.right = 0
        else:
            rect.left = self.screen_width
        return rect


class SpawnTimer:
    """Counts down to the next spawn, with a random gap between spawns."""

    def __init__(self, config: LavaConfig, rng: random.Random):
        self.config = config
        self.rng = rng
        self.remaining = 0.0
        self.restart()

    def next_gap(self) -> float:
        """Random wait before the following spawn."""
        return self.rng.uniform(self.config.min_gap, self.config.max_gap)

    def restart(self):
        """Wait the start-up delay (plus a random stagger) before the first spawn."""
        self.remaining = self.config.spawn_delay + self.next_gap()

    def tick(self, dt: float) -> bool:
        """Advance time; return True when a spawn is due and schedule the next."""
        self.remaining -= dt
        if self.remaining > 0:
            return False
        self.remaining += self.next_gap()
        return True


class LavaLane:
    """Spawns and moves several lava characters entering from one side.

    presets holds the lava settings for each difficulty; set_difficulty picks
    which one is live (MID until then).
    """

    def __init__(
        self,
        path: LanePath,
        presets: dict[Difficulty, LavaConfig],
        catalog: LavaCatalog,
        rng: random.Random | None = None,
    ):
        self.path = path
        self.presets = presets
        self.config = presets[Difficulty.MID]
        self.catalog = catalog
        self.timer = SpawnTimer(self.config, rng or random.Random())
        self.lavas: list[Lava] = []
        self.hold_spawns = False  # set by the flying lava to keep the screen clear

    def set_difficulty(self, difficulty: Difficulty):
        """Switch to a difficulty's lava settings and clear the lane."""
        self.config = self.presets[difficulty]
        self.timer.config = self.config
        self.catalog.use_types(self.config.types)
        self.reset()

    @property
    def drawn_over_player(self) -> bool:
        """Ground lava is drawn behind the player."""
        return False

    @property
    def direction(self) -> Direction:
        """Travel direction of every lava in this lane."""
        return self.path.direction

    def spawn(self) -> Lava:
        """Add the next lava type from the catalog at this lane's entry edge."""
        index = self.catalog.next_type()
        lava_type = self.catalog.types[index]
        lava = Lava(
            lava_type,
            self.catalog.frames_for(
                index, flip=self.direction == Direction.RIGHT_TO_LEFT
            ),
            self.path.spawn_rect(lava_type),
            self.direction * self.config.speed,
        )
        self.lavas.append(lava)
        return lava

    def update(self, dt: float, player):
        """Move lava, drop any that left the screen, and spawn when due.

        Everything freezes while the player is hurt.
        """
        if player.hurt_state.is_hurt:
            return

        for lava in self.lavas:
            lava.update(dt)
        self.lavas = [
            lava
            for lava in self.lavas
            if not lava.is_off_screen(self.path.screen_width)
        ]

        due = self.timer.tick(dt)
        if due and not self.hold_spawns and len(self.lavas) < self.config.max_per_side:
            self.spawn()

    def check_collision(self, player) -> bool:
        """Return True if any lava in this lane hits the player."""
        return any(lava.check_collision(player) for lava in self.lavas)

    def reset(self):
        """Clear the lane and wait the start-up delay before spawning again."""
        self.lavas.clear()
        self.hold_spawns = False
        self.timer.restart()

    def draw(self, screen):
        """Draw every lava in the lane."""
        for lava in self.lavas:
            lava.draw(screen)


def create_lanes(
    screen_width: int,
    ground_y: float,
    config: dict,
    rng: random.Random | None = None,
    *,
    difficulty: Difficulty = Difficulty.MID,
) -> list[LavaLane]:
    """Create a left-to-right lane and a right-to-left lane that never overlap.

    Both lanes meet at ground_y: left-entering lava stands on it and grows
    upward, right-entering lava hangs below it and grows downward. Their
    y-ranges therefore never overlap whatever the lava heights.
    """
    presets = {d: LavaConfig.from_dict(config, d) for d in Difficulty}
    catalog = LavaCatalog(presets[difficulty].types)
    rng = rng or random.Random()
    anchor_y = int(ground_y)
    lanes = [
        LavaLane(
            LanePath(screen_width, anchor_y, direction, grows_up=grows_up),
            presets,
            catalog,
            rng,
        )
        for direction, grows_up in (
            (Direction.LEFT_TO_RIGHT, True),
            (Direction.RIGHT_TO_LEFT, False),
        )
    ]
    for lane in lanes:
        lane.set_difficulty(difficulty)
    return lanes
