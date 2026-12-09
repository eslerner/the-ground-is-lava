"""Unit tests for the lava hazards: types, lanes, spawning and collisions."""

import os
import random

import pygame
import pytest

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

from config.configs import FlyingLavaConfig, GroundLavaConfig, LavaCharacterType
from config.data_structs import Difficulty, GameStateKey, LavaArt, TravelDirection
from controls.event_handler import process_pygame_events
from entities.flying_lava import create_all_lava_lanes
from entities.lava import (
    GroundLavaLane,
    LavaHazardLane,
    LavaTypeRotation,
    create_ground_lava_lanes,
)
from entities.player import Player
from entities.sprites import (
    LavaSpriteFrames,
    asset_images_directory,
    crop_frames_to_shared_bounds,
)
from main import update_game_frame
from ui.start_screen import StartScreen


def _game_geometry(config: dict) -> tuple[float, float]:
    """Return (player_y, lava_ground_y) exactly as main.init() lays them out."""
    center_height = config["screen_height"] / 2
    height_offset = center_height * 0.33
    return center_height + height_offset, center_height + height_offset * 1.3


def _game_setup(
    config: dict, seed: int = 0, difficulty: Difficulty = Difficulty.HARD
) -> tuple[Player, list[GroundLavaLane]]:
    """Player and lanes positioned as in the real game, with a seeded RNG.

    Defaults to HARD: every lava type, the most lava at once.
    """
    player_y, lava_ground_y = _game_geometry(config)
    player = Player(config["screen_width"] / 2, player_y, config)
    lanes = create_ground_lava_lanes(
        config["screen_width"],
        lava_ground_y,
        config,
        random.Random(seed),
        difficulty=difficulty,
    )
    return player, lanes


def _player_hitbox(player: Player) -> pygame.Rect:
    """Mirror the player rect used by LavaCharacter.hits_player."""
    radius = player.config.radius
    return pygame.Rect(
        player.pos.x - radius,
        player.pos.y - player.jump_state.z - radius,
        radius * 2,
        radius * 2,
    )


def _y_ranges_overlap(a: pygame.Rect, b: pygame.Rect) -> bool:
    return a.top < b.bottom and b.top < a.bottom


def _frame_bytes(surface: pygame.Surface) -> bytes:
    return pygame.image.tobytes(surface, "RGBA")


def _place_on_player(lane: GroundLavaLane, player: Player):
    """Spawn a lava in the lane and move it directly onto the player."""
    lava = lane.spawn_next_lava()
    lava.x = player.pos.x - lava.rect.width / 2
    lava.rect.x = int(lava.x)
    return lava


# --- Lava types --------------------------------------------------------------


def test_config_defines_one_lava_type_per_character(config):
    """Every lava-rock character is in play, each with its own name and height."""
    types = GroundLavaConfig.from_dict(config).types

    flying_art = {t.art for t in FlyingLavaConfig.from_dict(config).types}
    ground_art = set(LavaArt) - (flying_art - {LavaArt.MAGMA})
    assert {t.art for t in types} == ground_art, "Every ground character is used"
    assert len({t.name for t in types}) == len(types)
    assert len({t.height for t in types}) == len(types), "Every type has its own height"


@pytest.mark.parametrize("art", list(LavaArt))
def test_every_character_has_eight_frames_of_the_same_size(art):
    """Each character's art is a full 8-frame animation on one canvas size."""
    frames = LavaSpriteFrames.load_unscaled_frames(art)
    assert len(frames) == 8
    assert len({frame.get_size() for frame in frames}) == 1


def test_configured_aspect_ratios_match_the_art(config):
    """Each type's width/height matches its cropped art, so nothing is stretched."""
    flyers = FlyingLavaConfig.from_dict(config).types
    for lava_type in (*GroundLavaConfig.from_dict(config).types, *flyers):
        if lava_type.has_drawn_on_wings:
            continue  # the wings, not the art, set this one's width
        frames = LavaSpriteFrames.load_unscaled_frames(lava_type.art)
        width, height = crop_frames_to_shared_bounds(frames)[0].get_size()
        assert lava_type.aspect_ratio == pytest.approx(
            width / height, abs=0.02
        ), lava_type.name


def test_cropping_trims_unused_space_but_keeps_frames_aligned():
    """Frames lose the border none of them use, and all stay one size."""
    frames = LavaSpriteFrames.load_unscaled_frames(LavaArt.MAGMA)
    cropped = crop_frames_to_shared_bounds(frames)
    assert len({frame.get_size() for frame in cropped}) == 1
    assert cropped[0].get_height() < frames[0].get_height(), "Headroom is gone"
    for frame in cropped:
        bounds = frame.get_bounding_rect()
        assert bounds.bottom == frame.get_height(), "Feet stay on the bottom edge"


def test_lava_type_art_defaults_to_its_name():
    """A type named after a character uses that character's art."""
    assert LavaCharacterType.from_dict({"name": "basalt", "height": 40}).art is (
        LavaArt.BASALT
    )


def test_tinted_variant_can_reuse_another_characters_art():
    """A recoloured variant names the art it borrows."""
    variant = LavaCharacterType.from_dict(
        {"name": "frost", "height": 30, "tint": [90, 230, 255], "art": "pumice"}
    )
    assert variant.art is LavaArt.PUMICE
    assert variant.tint == (90, 230, 255)


def test_unknown_lava_art_is_a_configuration_error():
    """A typo in a type's art fails at load time, not mid-game."""
    with pytest.raises(ValueError):
        LavaCharacterType.from_dict({"name": "granite", "height": 40})


def test_lava_type_width_follows_height():
    """Width scales with height so the art keeps its proportions."""
    assert LavaCharacterType("a", 50).width == 57
    assert LavaCharacterType("b", 30).width == 34


def test_lava_type_aspect_ratio_is_configurable():
    """A type with a different shape scales its width from its own ratio."""
    assert LavaCharacterType("square", 40, aspect_ratio=1.0).width == 40
    assert LavaCharacterType("wide", 40, aspect_ratio=1.5).width == 60


def test_missing_lava_types_falls_back_to_default():
    """A config without lava_types still yields one usable type."""
    types = GroundLavaConfig.from_dict({}).types
    assert len(types) == 1
    assert types[0].height > 0


def test_lava_type_rotation_requires_a_type(config):  # pylint: disable=unused-argument
    """An empty type rotation is a configuration error."""
    with pytest.raises(ValueError):
        LavaTypeRotation(())


def test_lava_type_rotation_cycles_through_every_type_in_order(config):
    """Spawns walk through every type, then start over."""
    types = GroundLavaConfig.from_dict(config).types
    type_rotation = LavaTypeRotation(types)
    indices = [type_rotation.take_next_type_index() for _ in range(25)]
    assert indices == [i % len(types) for i in range(25)]


def test_every_type_looks_different(config):
    """Each type's frames are sized to the type and differ from every other type."""
    types = GroundLavaConfig.from_dict(config).types
    type_rotation = LavaTypeRotation(types)

    seen = set()
    for index, lava_type in enumerate(types):
        frame = type_rotation.frames_for_type(index, flip=False)[0]
        assert frame.get_size() == (lava_type.width, lava_type.height)
        # Compare at a common size so only the colours decide.
        normalised = pygame.transform.scale(frame, (45, 50))
        seen.add(_frame_bytes(normalised))
    assert len(seen) == len(types)


def test_right_to_left_frames_are_mirrored(config):
    """Lava entering from the right faces left."""
    type_rotation = LavaTypeRotation(GroundLavaConfig.from_dict(config).types)
    for index in range(len(type_rotation.types)):
        for facing_right, facing_left in zip(
            type_rotation.frames_for_type(index, flip=False),
            type_rotation.frames_for_type(index, flip=True),
        ):
            expected = pygame.transform.flip(facing_right, True, False)
            assert _frame_bytes(facing_left) == _frame_bytes(expected)


# --- Lanes and movement ------------------------------------------------------


def test_create_lanes_has_one_lane_per_direction(config):
    """One lane enters from the left, the other from the right."""
    _, lanes = _game_setup(config)
    assert [lane.direction for lane in lanes] == [
        TravelDirection.LEFT_TO_RIGHT,
        TravelDirection.RIGHT_TO_LEFT,
    ]
    assert (
        lanes[0].type_rotation is lanes[1].type_rotation
    ), "Both lanes share one type cycle"


def test_left_lane_spawns_off_left_edge_and_moves_right(config):
    """Left lane lava starts just off-screen left and travels right."""
    player, (left, _) = _game_setup(config)
    lava = left.spawn_next_lava()
    assert lava.rect.right == 0

    left.update(0.1, player)
    assert lava.x == pytest.approx(-lava.rect.width + abs(lava.velocity) * 0.1)


def test_right_lane_spawns_off_right_edge_and_moves_left(config):
    """Right lane lava starts just off-screen right and travels left."""
    player, (_, right) = _game_setup(config)
    screen_width = config["screen_width"]
    lava = right.spawn_next_lava()
    assert lava.rect.left == screen_width

    right.update(0.1, player)
    assert lava.x == pytest.approx(screen_width - abs(lava.velocity) * 0.1)


def test_lava_is_removed_after_leaving_the_screen(config):
    """Lava that has fully crossed the screen is dropped from its lane."""
    player, lanes = _game_setup(config)
    for lane in lanes:
        lane.spawn_next_lava()
    widest = max(t.width for t in lanes[0].type_rotation.types)
    crossing_time = (config["screen_width"] + widest + 1) / lanes[
        0
    ].config.speeds.min_speed
    for lane in lanes:
        lane.spawn_timer.remaining = 999  # no new spawns
        lane.update(crossing_time, player)
        assert not lane.lavas


def test_lanes_freeze_while_player_is_hurt(config):
    """Nothing moves or spawns while the player is recovering from a hit."""
    player, lanes = _game_setup(config)
    lava = lanes[0].spawn_next_lava()
    start_x = lava.x
    player.hurt_state.start_hurt_flash()

    lanes[0].update(10.0, player)
    assert lava.x == start_x
    assert len(lanes[0].lavas) == 1


# --- Heights and lane geometry -------------------------------------------------


def test_every_type_stays_in_its_lane_and_reaches_the_player(config):
    """For every type: lanes never share y-space and each overlaps a grounded player."""
    player, (left, right) = _game_setup(config)
    hitbox = _player_hitbox(player)

    left_rects = [left.spawn_next_lava().rect for _ in left.type_rotation.types]
    right_rects = [right.spawn_next_lava().rect for _ in right.type_rotation.types]

    for rect in left_rects:
        assert rect.bottom == left.path.anchor_y, "Left lava stands on the lane line"
        assert _y_ranges_overlap(rect, hitbox)
    for rect in right_rects:
        assert rect.top == right.path.anchor_y, "Right lava hangs below the line"
        assert _y_ranges_overlap(rect, hitbox)
    for a in left_rects:
        for b in right_rects:
            assert not _y_ranges_overlap(a, b)


def test_taller_left_lava_reaches_higher(config):
    """Different heights matter: a taller type needs a higher jump to clear."""
    _, (left, _) = _game_setup(config)
    rects = {}
    for _ in left.type_rotation.types:
        lava = left.spawn_next_lava()
        rects[lava.lava_type.height] = lava.rect
    heights = sorted(rects)
    tops = [rects[h].top for h in heights]
    assert tops == sorted(tops, reverse=True)


def _can_jump_over(
    config: dict,
    lane_index: int,
    type_index: int,
    difficulty: Difficulty = Difficulty.HARD,
    speed: float | None = None,
) -> bool:
    """Simulate frame by frame: is there a jump timing that clears this lava?

    speed overrides the lava's randomly picked speed.
    """
    frame_dt = 1 / 60
    player, lanes = _game_setup(config, difficulty=difficulty)
    lane = lanes[lane_index]
    for jump_frame in range(120):
        player.jump_state.land_on_ground()
        lane.lavas.clear()
        lane.type_rotation.next_index = type_index
        lava = lane.spawn_next_lava()
        if speed is not None:
            lava.velocity = lava.direction * speed
        # Start the lava one second's travel away from the player.
        lava.x = (
            player.pos.x - lava.direction * abs(lava.velocity) - lava.rect.width / 2
        )
        lava.rect.x = int(lava.x)

        for frame in range(180):
            if frame == jump_frame:
                player.jump_state.start_jump()
            player.jump_state.advance_and_check_landed(frame_dt)
            lava.update(frame_dt)
            if lava.hits_player(player):
                break
        else:
            return True
    return False


@pytest.mark.parametrize("difficulty", list(Difficulty))
@pytest.mark.parametrize("lane_index", [0, 1])
def test_every_type_can_be_jumped_at_every_speed(config, lane_index, difficulty):
    """At every difficulty, no lava is too tall or slow for a well-timed jump.

    Checked at both ends of the speed range: slow lava stays under the
    player longest, fast lava gives the least time to react.
    """
    lava_config = GroundLavaConfig.from_dict(config, difficulty)
    for speed in (lava_config.speeds.min_speed, lava_config.speeds.max_speed):
        for type_index in range(len(lava_config.types)):
            assert _can_jump_over(
                config, lane_index, type_index, difficulty, speed
            ), f"{difficulty}: type {type_index} in lane {lane_index} at {speed}"


def test_jump_check_catches_lava_that_is_too_tall(config):
    """Sanity check for the test above: a giant left-lane lava can't be cleared."""
    config = {
        **config,
        "lava_types": [{"name": "giant", "height": 100, "art": "magma"}],
        "difficulties": {},
    }
    assert not _can_jump_over(config, 0, 0)


# --- Multiple lava at once ---------------------------------------------------


def _simulate(
    config: dict,
    seconds: float,
    seed: int = 0,
    difficulty: Difficulty = Difficulty.HARD,
):
    """Run both lanes with a player who never gets hit; yield each frame's lanes."""
    frame_dt = 1 / 60
    player, lanes = _game_setup(config, seed, difficulty)
    player.pos.y = -10_000  # out of reach, so collisions never interrupt
    for _ in range(int(seconds / frame_dt)):
        for lane in lanes:
            lane.update(frame_dt, player)
        yield lanes


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_two_or_three_lava_cross_from_each_side_at_once(config, seed):
    """On HARD each side regularly has 2-3 lava on screen together, never more."""
    max_per_side = GroundLavaConfig.from_dict(config, Difficulty.HARD).max_per_side
    assert max_per_side == 3
    peaks = [0, 0]
    for lanes in _simulate(config, 30.0, seed):
        for i, lane in enumerate(lanes):
            assert len(lane.lavas) <= max_per_side
            peaks[i] = max(peaks[i], len(lane.lavas))
    assert all(peak >= 2 for peak in peaks), peaks
    assert max(peaks) == max_per_side


def test_all_lava_on_screen_look_different(config):
    """Because types cycle, no two lava on screen at once are the same type."""
    for lanes in _simulate(config, 30.0):
        names = [lava.lava_type.name for lane in lanes for lava in lane.lavas]
        assert len(names) == len(set(names)), names


def test_every_type_appears_during_play(config):
    """Over a short session every lava type shows up."""
    seen = set()
    for lanes in _simulate(config, 20.0):
        seen.update(lava.lava_type.name for lane in lanes for lava in lane.lavas)
    assert len(seen) == len(GroundLavaConfig.from_dict(config).types)


def test_lava_crosses_at_varied_speeds(config):
    """Characters don't all move alike: speeds spread across the range."""
    speeds = set()
    for lanes in _simulate(config, 30.0):
        speeds.update(abs(lava.velocity) for lane in lanes for lava in lane.lavas)
    lava_config = GroundLavaConfig.from_dict(config, Difficulty.HARD)
    assert len(speeds) > 5
    assert all(
        lava_config.speeds.min_speed <= speed <= lava_config.speeds.max_speed
        for speed in speeds
    )


def _gap_between(ahead, behind, screen_width: int) -> float:
    """Pixels between the back of ahead and the front of behind, in one lane."""
    return (
        ahead.trailing_edge_distance_from_entry(screen_width)
        - behind.trailing_edge_distance_from_entry(screen_width)
        - behind.rect.width
    )


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_faster_lava_never_closes_in_on_slower_lava_ahead(config, seed):
    """Neighbours in a lane never get closer than min_spacing.

    A follower that entered closer than that never closes in at all.
    """
    min_spacing = GroundLavaConfig.from_dict(config, Difficulty.HARD).speeds.min_spacing
    screen_width = config["screen_width"]
    closest_allowed = {}
    for lanes in _simulate(config, 30.0, seed):
        for lane in lanes:
            for ahead, behind in zip(lane.lavas, lane.lavas[1:]):
                gap = _gap_between(ahead, behind, screen_width)
                pair = (ahead, behind)  # keeps both alive, so no reuse
                closest_allowed.setdefault(pair, min(min_spacing, gap))
                # One pixel of slack for rects snapping to whole pixels.
                assert gap >= closest_allowed[pair] - 1


def _lava_ahead_at(lane: GroundLavaLane, distance_from_entry: float, speed: float):
    """Spawn a lava in lane with its back edge distance_from_entry past the entry."""
    lava = lane.spawn_next_lava()
    lava.velocity = lava.direction * speed
    if lava.direction == TravelDirection.LEFT_TO_RIGHT:
        lava.x = distance_from_entry
    else:
        lava.x = lane.path.screen_width - distance_from_entry - lava.rect.width
    lava.rect.x = int(lava.x)
    return lava


@pytest.mark.parametrize("lane_index", [0, 1])
def test_follower_speed_limit_closes_gap_to_min_spacing_at_exit(config, lane_index):
    """A follower at the speed limit is exactly min_spacing behind as the leader exits."""
    _, lanes = _game_setup(config)
    lane = lanes[lane_index]
    screen_width = lane.path.screen_width
    ahead = _lava_ahead_at(lane, 700.0, 350.0)
    limit = lane.speed_picker.fastest_speed_that_keeps_spacing(ahead, screen_width)
    time_until_exit = (screen_width - 700.0) / 350.0
    gap_at_exit = 700.0 - (limit - 350.0) * time_until_exit
    assert gap_at_exit == pytest.approx(lane.config.speeds.min_spacing)


def test_follower_never_has_to_go_slower_than_the_lava_ahead(config):
    """When the gap is already at min_spacing the limit is the leader's speed."""
    _, (lane, _) = _game_setup(config)
    ahead = _lava_ahead_at(lane, lane.config.speeds.min_spacing / 2, 400.0)
    limit = lane.speed_picker.fastest_speed_that_keeps_spacing(
        ahead, lane.path.screen_width
    )
    assert limit == 400.0


def test_picked_speeds_stay_in_range_and_respect_the_leader(config):
    """Followers pick within range and never above the speed limit."""
    _, (lane, _) = _game_setup(config)
    screen_width = lane.path.screen_width
    ahead = _lava_ahead_at(lane, 400.0, lane.config.speeds.min_speed)
    limit = lane.speed_picker.fastest_speed_that_keeps_spacing(ahead, screen_width)
    for _ in range(200):
        free = lane.speed_picker.pick_speed_to_follow(None, screen_width)
        following = lane.speed_picker.pick_speed_to_follow(ahead, screen_width)
        assert lane.config.speeds.min_speed <= free <= lane.config.speeds.max_speed
        assert lane.config.speeds.min_speed <= following <= limit


def test_spawn_gaps_stay_within_configured_range(config):
    """Random gaps between spawns respect lava_min_gap and lava_max_gap."""
    _, (lane, _) = _game_setup(config)
    for _ in range(200):
        gap = lane.spawn_timer.random_gap_between_spawns()
        assert lane.config.min_gap <= gap <= lane.config.max_gap


# --- Collisions and resets ---------------------------------------------------


def test_lava_collision_reduces_lives(config):
    """When lava collides with a ground-level player, a life is lost."""
    player, lanes = _game_setup(config)
    _place_on_player(lanes[0], player)

    initial_lives = player.hud.lives
    assert initial_lives > 0

    state = {GameStateKey.RUNNING: True, GameStateKey.DT: 0.0, "phase": "PLAYING"}
    update_game_frame(state, player, lanes, float(config["screen_width"]))

    assert (
        player.hud.lives == initial_lives - 1
    ), "Player should lose 1 life upon colliding with lava"


@pytest.mark.parametrize("lane_index", [0, 1])
def test_hit_from_either_lane_clears_all_lanes(config, lane_index):
    """A hit from either side costs a life and clears every lane for the respawn."""
    player, lanes = _game_setup(config)
    for lane in lanes:
        lane.spawn_next_lava()
    _place_on_player(lanes[lane_index], player)

    state = {GameStateKey.RUNNING: True, GameStateKey.DT: 0.0, "phase": "PLAYING"}
    initial_lives = player.lives
    update_game_frame(state, player, lanes, float(config["screen_width"]))

    assert player.lives == initial_lives - 1
    assert all(not lane.lavas for lane in lanes)


def test_jumping_player_is_not_hit(config):
    """A player high in the air clears lava from both lanes."""
    player, lanes = _game_setup(config)
    for lane in lanes:
        _place_on_player(lane, player)
    player.jump_state.z = 200.0
    assert not any(lane.hits_player(player) for lane in lanes)


def test_restart_clears_every_lane(config):
    """Restarting after Game Over clears all lava and restarts the spawn delay."""
    player, lanes = _game_setup(config)
    for lane in lanes:
        lane.spawn_next_lava()
        lane.spawn_next_lava()

    player.hud.lives = 0
    player.hud.start_game_over_fade()
    player.hud.game_over_timer = 0.0
    state = {GameStateKey.RUNNING: True, GameStateKey.DT: 0.0, "phase": "GAME_OVER"}

    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    process_pygame_events(state, player, lanes, StartScreen())

    assert state["phase"] == "PLAYING"
    for lane in lanes:
        assert not lane.lavas
        assert (
            lane.spawn_timer.remaining >= lane.config.spawn_delay + lane.config.min_gap
        )


# --- Shared lane behaviour ---------------------------------------------------


def test_every_lane_shares_the_hazard_lane_interface(config):
    """The game loop gets flying and ground lanes that all work the same way."""
    player_y, ground_y = _game_geometry(config)
    player = Player(640.0, player_y, config)
    lanes = create_all_lava_lanes(
        1280, ground_y, player.config, config, random.Random(0)
    )
    assert all(isinstance(lane, LavaHazardLane) for lane in lanes)
    assert [lane.is_drawn_in_front_of_player for lane in lanes] == [True, False, False]


def test_hazard_lane_cannot_be_used_without_its_spawning_rules():
    """The shared base is abstract: each kind of lane must say how it spawns."""
    with pytest.raises(TypeError):
        LavaHazardLane()  # pylint: disable=abstract-class-instantiated


def test_spawner_mirrors_characters_entering_from_the_right(config):
    """A right-to-left character gets the mirrored frames and a leftward velocity."""
    _, (left, right) = _game_setup(config)
    left_lava = left.spawner.spawn_next_character(400.0)
    right.type_rotation.next_index = 0
    left.type_rotation.next_index = 0
    right_lava = right.spawner.spawn_next_character(400.0)
    assert left_lava.velocity == 400.0 and right_lava.velocity == -400.0
    left_frame = left_lava.animation.get_current_frame()
    mirrored = pygame.transform.flip(left_frame, True, False)
    assert pygame.image.tobytes(
        right_lava.animation.get_current_frame(), "RGBA"
    ) == pygame.image.tobytes(mirrored, "RGBA")


def test_moving_drops_only_characters_that_left_the_screen(config):
    """Characters still crossing stay; ones past the exit edge are dropped."""
    _, (left, _) = _game_setup(config)
    staying = left.spawn_next_lava()
    leaving = left.spawn_next_lava()
    leaving.x = 2000.0
    kept = LavaHazardLane.move_and_keep_on_screen([staying, leaving], 0.0, 1280)
    assert kept == [staying]


def test_images_directory_holds_the_game_art():
    """Every loader reads from one images folder, and the art is there."""
    images = asset_images_directory()
    assert (images / "heart.png").exists()
    assert (images / "lava_magma_1.png").exists()
