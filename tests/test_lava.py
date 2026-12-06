"""Unit tests for the lava hazards: types, lanes, spawning and collisions."""

import os
import random

import pygame
import pytest

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

from config.configs import GroundLavaConfig, LavaCharacterType
from config.data_structs import Difficulty, GameStateKey, TravelDirection
from controls.event_handler import process_pygame_events
from entities.lava import GroundLavaLane, LavaTypeRotation, create_ground_lava_lanes
from entities.player import Player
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


def test_config_defines_ten_distinct_lava_types(config):
    """Ten lava types, each with its own name, height and colour."""
    types = GroundLavaConfig.from_dict(config).types

    assert len(types) == 10
    assert len({t.name for t in types}) == 10
    assert len({t.height for t in types}) == 10, "Every type has its own height"
    assert len({t.tint for t in types}) == 10, "Every type has its own colour"


def test_lava_type_width_follows_height():
    """Width scales with height so the art keeps its proportions."""
    assert LavaCharacterType("a", 50).width == 45
    assert LavaCharacterType("b", 30).width == 27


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
    """An empty catalog is a configuration error."""
    with pytest.raises(ValueError):
        LavaTypeRotation(())


def test_lava_type_rotation_cycles_through_every_type_in_order(config):
    """Spawns walk through all ten types, then start over."""
    catalog = LavaTypeRotation(GroundLavaConfig.from_dict(config).types)
    indices = [catalog.take_next_type_index() for _ in range(25)]
    assert indices == [i % 10 for i in range(25)]


def test_every_type_looks_different(config):
    """Each type's frames are sized to the type and differ from every other type."""
    types = GroundLavaConfig.from_dict(config).types
    catalog = LavaTypeRotation(types)

    seen = set()
    for index, lava_type in enumerate(types):
        frame = catalog.frames_for_type(index, flip=False)[0]
        assert frame.get_size() == (lava_type.width, lava_type.height)
        # Compare at a common size so only the colours decide.
        normalised = pygame.transform.scale(frame, (45, 50))
        seen.add(_frame_bytes(normalised))
    assert len(seen) == len(types)


def test_right_to_left_frames_are_mirrored(config):
    """Lava entering from the right faces left."""
    catalog = LavaTypeRotation(GroundLavaConfig.from_dict(config).types)
    for index in range(len(catalog.types)):
        for facing_right, facing_left in zip(
            catalog.frames_for_type(index, flip=False),
            catalog.frames_for_type(index, flip=True),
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
    assert lanes[0].catalog is lanes[1].catalog, "Both lanes share one type cycle"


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
    crossing_time = (config["screen_width"] + 100) / lanes[0].config.speed
    for lane in lanes:
        lane.timer.remaining = 999  # no new spawns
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

    left_rects = [left.spawn_next_lava().rect for _ in left.catalog.types]
    right_rects = [right.spawn_next_lava().rect for _ in right.catalog.types]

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
    for _ in left.catalog.types:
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
) -> bool:
    """Simulate frame by frame: is there a jump timing that clears this lava?"""
    frame_dt = 1 / 60
    player, lanes = _game_setup(config, difficulty=difficulty)
    lane = lanes[lane_index]
    for jump_frame in range(120):
        player.jump_state.land_on_ground()
        lane.lavas.clear()
        lane.catalog.next_index = type_index
        lava = lane.spawn_next_lava()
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
def test_every_type_can_be_jumped(config, lane_index, difficulty):
    """At every difficulty, no lava is too tall or slow for a well-timed jump."""
    for type_index in range(len(GroundLavaConfig.from_dict(config, difficulty).types)):
        assert _can_jump_over(
            config, lane_index, type_index, difficulty
        ), f"{difficulty}: lava type {type_index} in lane {lane_index} can't be jumped"


def test_jump_check_catches_lava_that_is_too_tall(config):
    """Sanity check for the test above: a giant left-lane lava can't be cleared."""
    config = {
        **config,
        "lava_types": [{"name": "giant", "height": 100}],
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


def test_all_ten_types_appear_during_play(config):
    """Over a short session every lava type shows up."""
    seen = set()
    for lanes in _simulate(config, 20.0):
        seen.update(lava.lava_type.name for lane in lanes for lava in lane.lavas)
    assert len(seen) == 10


def test_spawn_gaps_stay_within_configured_range(config):
    """Random gaps between spawns respect lava_min_gap and lava_max_gap."""
    _, (lane, _) = _game_setup(config)
    for _ in range(200):
        gap = lane.timer.random_gap_between_spawns()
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
        assert lane.timer.remaining >= lane.config.spawn_delay + lane.config.min_gap
