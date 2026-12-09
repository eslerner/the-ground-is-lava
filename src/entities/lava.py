"""Module for the moving lava hazards."""

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace

import pygame

from config.configs import GroundLavaConfig, LavaCharacterType, LavaSpeedConfig
from config.data_structs import Difficulty, LavaArt, TravelDirection
from entities.frame_timer import AnimationFrameTimer
from entities.sprites import LavaSpriteFrames


class LavaFrameAnimation:
    """Cycles through a lava character's bouncy animation frames."""

    def __init__(self, frames: list[pygame.Surface], frame_duration: float = 0.1):
        self.frames = frames
        self.frame_index = 0
        self.frame_timer = AnimationFrameTimer(frame_duration)

    def update(self, dt: float):
        """Advance to the next frame once the frame duration has elapsed."""
        if self.frame_timer.is_next_frame_due(dt):
            self.frame_index = (self.frame_index + 1) % len(self.frames)

    def get_current_frame(self) -> pygame.Surface:
        """Return the active animation frame."""
        return self.frames[self.frame_index]


class LavaTypeRotation:
    """The lava types in play, cycled in order so neighbours never look alike.

    One rotation is shared by both ground lanes, so consecutive spawns on either side
    take consecutive types. Each character's art is loaded on first use, and
    frames are built once per type and direction, then kept when the
    difficulty changes which types are in play.
    """

    def __init__(self, types: tuple[LavaCharacterType, ...]):
        self._raw_frames_by_art: dict[LavaArt, list[pygame.Surface]] = {}
        self._frames: dict[tuple[LavaCharacterType, bool], list[pygame.Surface]] = {}
        self.types: tuple[LavaCharacterType, ...] = ()
        self.next_index = 0
        self.switch_to_types(types)

    def switch_to_types(self, types: tuple[LavaCharacterType, ...]):
        """Switch the types in play and restart the cycle from the first."""
        if not types:
            raise ValueError("LavaTypeRotation needs at least one lava type")
        self.types = types
        self.next_index = 0

    def take_next_type_index(self) -> int:
        """Return the index of the next type in the cycle and advance it."""
        index = self.next_index
        self.next_index = (self.next_index + 1) % len(self.types)
        return index

    def frames_for_type(self, index: int, flip: bool) -> list[pygame.Surface]:
        """Return (building on first use) the frames for a type and facing."""
        lava_type = self.types[index]
        key = (lava_type, flip)
        if key not in self._frames:
            if lava_type.art not in self._raw_frames_by_art:
                self._raw_frames_by_art[lava_type.art] = (
                    LavaSpriteFrames.load_unscaled_frames(lava_type.art)
                )
            build = (
                LavaSpriteFrames.build_flying_lava_frames
                if lava_type.has_drawn_on_wings
                else LavaSpriteFrames.build_ground_lava_frames
            )
            self._frames[key] = build(
                self._raw_frames_by_art[lava_type.art],
                (lava_type.width, lava_type.height),
                tint=lava_type.tint,
                flip=flip,
            ).frames
        return self._frames[key]


class LavaCharacter:
    """A single lava character crossing the screen in one direction."""

    def __init__(
        self,
        lava_type: LavaCharacterType,
        frames: list[pygame.Surface],
        rect: pygame.Rect,
        velocity: float,
    ):
        """velocity is in pixels/second: positive moves right, negative left."""
        self.lava_type = lava_type
        self.rect = rect
        self.x = float(rect.x)
        self.velocity = velocity
        self.animation = LavaFrameAnimation(frames)

    @property
    def direction(self) -> TravelDirection:
        """Travel direction, from the sign of the velocity."""
        return (
            TravelDirection.LEFT_TO_RIGHT
            if self.velocity >= 0
            else TravelDirection.RIGHT_TO_LEFT
        )

    def update(self, dt: float):
        """Move along the lane and animate."""
        self.x += self.velocity * dt
        self.rect.x = int(self.x)
        self.animation.update(dt)

    def trailing_edge_distance_from_entry(self, screen_width: int) -> float:
        """How far the character's back edge is past the edge it entered from."""
        if self.direction == TravelDirection.LEFT_TO_RIGHT:
            return self.x
        return screen_width - (self.x + self.rect.width)

    def has_fully_left_screen(self, screen_width: int) -> bool:
        """Return True once fully past the exit edge for this direction."""
        if self.direction == TravelDirection.LEFT_TO_RIGHT:
            return self.x > screen_width
        return self.x + self.rect.width < 0

    def hits_player(self, player) -> bool:
        """Check if the player hits this lava."""
        if player.hurt_state.is_hurt:
            return False

        return player.hitbox().colliderect(self.rect)

    def draw(self, screen):
        """Draw the current animation frame."""
        screen.blit(self.animation.get_current_frame(), self.rect)


@dataclass(frozen=True)
class LavaLanePath:
    """Where a lane runs: direction of travel and the edge its lava sits on.

    anchor_y is the lane's fixed edge. When grows_up is True lava stands on it
    (bottom = anchor_y, taller lava reaches higher); otherwise lava hangs from
    it (top = anchor_y, taller lava reaches lower).
    """

    screen_width: int
    anchor_y: int
    direction: TravelDirection
    grows_up: bool

    def offscreen_spawn_rect(self, lava_type: LavaCharacterType) -> pygame.Rect:
        """Rect for a new lava of this type, just off-screen on the entry side."""
        rect = pygame.Rect(0, 0, lava_type.width, lava_type.height)
        if self.grows_up:
            rect.bottom = self.anchor_y
        else:
            rect.top = self.anchor_y
        if self.direction == TravelDirection.LEFT_TO_RIGHT:
            rect.right = 0
        else:
            rect.left = self.screen_width
        return rect


class LavaSpawnTimer:
    """Counts down to the next spawn, with a random gap between spawns."""

    def __init__(self, config: GroundLavaConfig, rng: random.Random):
        self.config = config
        self.rng = rng
        self.remaining = 0.0
        self.restart_with_startup_delay()

    def random_gap_between_spawns(self) -> float:
        """Random wait before the following spawn."""
        return self.rng.uniform(self.config.min_gap, self.config.max_gap)

    def restart_with_startup_delay(self):
        """Wait the start-up delay (plus a random stagger) before the first spawn."""
        self.remaining = self.config.spawn_delay + self.random_gap_between_spawns()

    def count_down_and_check_spawn_due(self, dt: float) -> bool:
        """Advance time; return True when a spawn is due and schedule the next."""
        self.remaining -= dt
        if self.remaining > 0:
            return False
        self.remaining += self.random_gap_between_spawns()
        return True


class LavaSpeedPicker:
    """Picks each new character's speed at random within the configured range.

    A character entering behind a slower one is held back just enough that it
    never closes the gap below config.min_spacing before the slower one has
    left the screen, so faster lava can't catch up and pile onto slower lava.
    """

    def __init__(self, config: LavaSpeedConfig, rng: random.Random):
        self.config = config
        self.rng = rng

    def pick_random_speed(self) -> float:
        """A random speed between the slowest and fastest allowed."""
        return self.rng.uniform(self.config.min_speed, self.config.max_speed)

    def pick_speed_to_follow(
        self, character_ahead: LavaCharacter | None, screen_width: int
    ) -> float:
        """A random speed for a character entering behind character_ahead.

        With nothing ahead, any speed in range will do.
        """
        speed = self.pick_random_speed()
        if character_ahead is None:
            return speed
        return min(
            speed, self.fastest_speed_that_keeps_spacing(character_ahead, screen_width)
        )

    def fastest_speed_that_keeps_spacing(
        self, character_ahead: LavaCharacter, screen_width: int
    ) -> float:
        """Top speed that keeps min_spacing behind character_ahead until it exits.

        Never below character_ahead's own speed, so a follower can always
        match it and the gap never shrinks.
        """
        speed_ahead = abs(character_ahead.velocity)
        gap = character_ahead.trailing_edge_distance_from_entry(screen_width)
        distance_to_exit = screen_width - gap
        closable_gap = gap - self.config.min_spacing
        if closable_gap <= 0 or distance_to_exit <= 0:
            return speed_ahead
        time_until_exit = distance_to_exit / speed_ahead
        return speed_ahead + closable_gap / time_until_exit


@dataclass
class LavaCharacterSpawner:
    """Creates lava characters on a lane path, taking lava types in turn."""

    path: LavaLanePath
    type_rotation: LavaTypeRotation

    def spawn_next_character(
        self, speed: float, direction: TravelDirection | None = None
    ) -> LavaCharacter:
        """The next type's character, just off-screen on its entry side.

        direction overrides the path's own (flyers pick a side each time);
        right-to-left characters get mirrored frames.
        """
        path = (
            self.path if direction is None else replace(self.path, direction=direction)
        )
        index = self.type_rotation.take_next_type_index()
        lava_type = self.type_rotation.types[index]
        frames = self.type_rotation.frames_for_type(
            index, flip=path.direction == TravelDirection.RIGHT_TO_LEFT
        )
        return LavaCharacter(
            lava_type,
            frames,
            path.offscreen_spawn_rect(lava_type),
            path.direction * speed,
        )


class LavaHazardLane(ABC):
    """A lane of lava characters that the game loop updates, checks and draws.

    Ground and flying lanes share this interface, so the loop treats every
    lane alike. Subclasses decide when characters spawn; colliding, drawing
    and dropping characters that left the screen are shared here.
    """

    @property
    @abstractmethod
    def on_screen_characters(self) -> list[LavaCharacter]:
        """The lane's characters currently crossing the screen."""

    @property
    @abstractmethod
    def is_drawn_in_front_of_player(self) -> bool:
        """Whether this lane is drawn over the player (else behind)."""

    @abstractmethod
    def set_difficulty(self, difficulty: Difficulty) -> None:
        """Switch to a difficulty's settings and start the lane over."""

    @abstractmethod
    def clear_and_restart(self) -> None:
        """Remove every character and restart the lane's spawn countdown."""

    @abstractmethod
    def update(self, dt: float, player) -> None:
        """Move characters and spawn new ones when due."""

    def hits_player(self, player) -> bool:
        """Return True if any character in this lane hits the player."""
        return any(lava.hits_player(player) for lava in self.on_screen_characters)

    def draw(self, screen) -> None:
        """Draw every character in the lane."""
        for lava in self.on_screen_characters:
            lava.draw(screen)

    @staticmethod
    def move_and_keep_on_screen(
        characters: list[LavaCharacter], dt: float, screen_width: int
    ) -> list[LavaCharacter]:
        """Move every character; return the ones that haven't left the screen."""
        for lava in characters:
            lava.update(dt)
        return [
            lava for lava in characters if not lava.has_fully_left_screen(screen_width)
        ]


class GroundLavaLane(LavaHazardLane):
    """Spawns and moves several lava characters entering from one side.

    presets holds the lava settings for each difficulty; set_difficulty picks
    which one is live (MID until then).
    """

    def __init__(
        self,
        path: LavaLanePath,
        presets: dict[Difficulty, GroundLavaConfig],
        type_rotation: LavaTypeRotation,
        rng: random.Random | None = None,
    ):
        self.spawner = LavaCharacterSpawner(path, type_rotation)
        self.presets = presets
        self.config = presets[Difficulty.MID]
        rng = rng or random.Random()
        self.spawn_timer = LavaSpawnTimer(self.config, rng)
        self.speed_picker = LavaSpeedPicker(self.config.speeds, rng)
        self.lavas: list[LavaCharacter] = []
        self.spawns_paused = False  # set by the flying lava to keep the screen clear

    def set_difficulty(self, difficulty: Difficulty):
        """Switch to a difficulty's lava settings and clear the lane."""
        self.config = self.presets[difficulty]
        self.spawn_timer.config = self.config
        self.speed_picker.config = self.config.speeds
        self.type_rotation.switch_to_types(self.config.types)
        self.clear_and_restart()

    @property
    def on_screen_characters(self) -> list[LavaCharacter]:
        """The lava currently crossing in this lane."""
        return self.lavas

    @property
    def is_drawn_in_front_of_player(self) -> bool:
        """Ground lava is drawn behind the player."""
        return False

    @property
    def path(self) -> LavaLanePath:
        """Where this lane's lava runs."""
        return self.spawner.path

    @property
    def type_rotation(self) -> LavaTypeRotation:
        """The lava types this lane takes in turn (shared with the other lane)."""
        return self.spawner.type_rotation

    @property
    def direction(self) -> TravelDirection:
        """Travel direction of every lava in this lane."""
        return self.path.direction

    def spawn_next_lava(self) -> LavaCharacter:
        """Add the next lava type at this lane's entry edge, at its own speed.

        It never goes fast enough to catch up with the lava entered before it.
        """
        character_ahead = self.lavas[-1] if self.lavas else None
        speed = self.speed_picker.pick_speed_to_follow(
            character_ahead, self.path.screen_width
        )
        lava = self.spawner.spawn_next_character(speed)
        self.lavas.append(lava)
        return lava

    def update(self, dt: float, player):
        """Move lava, drop any that left the screen, and spawn when due.

        Everything freezes while the player is hurt.
        """
        if player.hurt_state.is_hurt:
            return

        self.lavas = self.move_and_keep_on_screen(
            self.lavas, dt, self.path.screen_width
        )

        due = self.spawn_timer.count_down_and_check_spawn_due(dt)
        if (
            due
            and not self.spawns_paused
            and len(self.lavas) < self.config.max_per_side
        ):
            self.spawn_next_lava()

    def clear_and_restart(self):
        """Clear the lane and wait the start-up delay before spawning again."""
        self.lavas.clear()
        self.spawns_paused = False
        self.spawn_timer.restart_with_startup_delay()


def create_ground_lava_lanes(
    screen_width: int,
    ground_y: float,
    config: dict,
    rng: random.Random | None = None,
    *,
    difficulty: Difficulty = Difficulty.MID,
) -> list[GroundLavaLane]:
    """Create a left-to-right lane and a right-to-left lane that never overlap.

    Both lanes meet at ground_y: left-entering lava stands on it and grows
    upward, right-entering lava hangs below it and grows downward. Their
    y-ranges therefore never overlap whatever the lava heights.
    """
    presets = {d: GroundLavaConfig.from_dict(config, d) for d in Difficulty}
    shared_type_rotation = LavaTypeRotation(presets[difficulty].types)
    rng = rng or random.Random()
    anchor_y = int(ground_y)
    lanes = [
        GroundLavaLane(
            LavaLanePath(screen_width, anchor_y, direction, grows_up=grows_up),
            presets,
            shared_type_rotation,
            rng,
        )
        for direction, grows_up in (
            (TravelDirection.LEFT_TO_RIGHT, True),
            (TravelDirection.RIGHT_TO_LEFT, False),
        )
    ]
    for lane in lanes:
        lane.set_difficulty(difficulty)
    return lanes
