"""Unit tests for flying lava, crouching, and keeping crouch + jump both possible."""

import itertools
import os
import random
from collections import defaultdict

import pygame
import pytest

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

from config.configs import FlyingLavaConfig, PlayerConfig
from config.data_structs import (
    Difficulty,
    FlyingLavaPhase,
    GameStateKey,
    LavaArt,
    TravelDirection,
)
from entities.flying_lava import (
    FlyingLavaLane,
    create_all_lava_lanes,
    flying_lava_bottom_y,
)
from entities.lava import GroundLavaLane, LavaCharacter
from entities.player import Player
from main import (
    SceneryAndOverlays,
    create_initial_game_state,
    draw_game_frame,
    update_game_frame,
)
from ui.background import VolcanoBackdrop
from ui.start_screen import StartScreen


def _held_keys(*held: int) -> defaultdict:
    """Stand-in for pygame.key.get_pressed() with a chosen set of held keys."""
    return defaultdict(bool, {key: True for key in held})


def _game_geometry(config: dict) -> tuple[float, float]:
    """(player_y, lava_ground_y) exactly as main.init() lays them out."""
    center_height = config["screen_height"] / 2
    height_offset = center_height * 0.33
    return center_height + height_offset, center_height + height_offset * 1.3


def _setup(
    config: dict,
    difficulty: Difficulty = Difficulty.HARD,
    seed: int = 0,
    *,
    x: float = 640.0,
    is_mobile: bool = False,
) -> tuple[Player, FlyingLavaLane, list[GroundLavaLane]]:
    """Player and every hazard lane laid out as in the real game."""
    player_y, ground_y = _game_geometry(config)
    player = Player(x, player_y, config, is_mobile=is_mobile)
    lanes = create_all_lava_lanes(
        1280, ground_y, player.config, config, random.Random(seed)
    )
    for lane in lanes:
        lane.set_difficulty(difficulty)
    flyer_lane, *ground = lanes
    return player, flyer_lane, ground


def _crouch(player: Player, monkeypatch, crouching: bool = True) -> None:
    """Hold (or release) S and let the player react."""
    keys = _held_keys(pygame.K_s) if crouching else _held_keys()
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: keys)
    player.update(0.0)


def _y_overlap(a: pygame.Rect, b: pygame.Rect) -> int:
    return min(a.bottom, b.bottom) - max(a.top, b.top)


class _FixedDirection(random.Random):
    """An RNG whose choice() always picks one direction (for flyer sides)."""

    def __init__(self, direction: TravelDirection) -> None:
        super().__init__(0)
        self.direction = direction

    def choice(self, seq):
        return self.direction if self.direction in seq else super().choice(seq)


# --- Crouching shrinks the hitbox ----------------------------------------------


def test_standing_hitbox_is_unchanged(config):
    """Standing: the same 80x80 box centred on the player as before crouching existed."""
    player, _, _ = _setup(config)
    radius = player.config.radius
    expected = pygame.Rect(
        player.pos.x - radius, player.pos.y - radius, radius * 2, radius * 2
    )
    assert player.hitbox() == expected


def test_crouching_lowers_the_top_and_keeps_the_feet(config, monkeypatch):
    """Crouched: same feet, top lowered to the crouch sprite's height."""
    player, _, _ = _setup(config)
    standing = player.hitbox()
    _crouch(player, monkeypatch)
    crouched = player.hitbox()

    assert player.is_crouching
    assert crouched.bottom == standing.bottom
    assert crouched.height == player.config.crouching_height < standing.height
    assert all(
        frame.get_height() == crouched.height
        for frame in player.animation.sprites.crouch_right
    )


def test_jumping_lifts_the_whole_hitbox(config):
    """A jump raises the hitbox; it doesn't shrink it."""
    player, _, _ = _setup(config)
    standing = player.hitbox()
    player.jump_state.z = 30.0
    assert player.hitbox().bottom == standing.bottom - 30
    assert player.hitbox().height == standing.height


def test_cannot_crouch_mid_jump(config, monkeypatch):
    """Holding S in the air does nothing until the player lands."""
    player, _, _ = _setup(config)
    player.jump_state.start_jump()
    player.jump_state.advance_and_check_landed(0.05)
    _crouch(player, monkeypatch)
    assert not player.is_crouching


def test_crouch_ratio_is_configurable(config):
    """player_crouch_ratio sets both the crouch sprite and the crouch hitbox."""
    player = Player(640.0, 478.0, {**config, "player_crouch_ratio": 0.5})
    assert player.config.crouching_height == 40
    assert player.animation.sprites.crouch_right[0].get_height() == 40


# --- Flight height --------------------------------------------------------------


def test_flyer_hits_a_standing_player_and_misses_a_crouching_one(config, monkeypatch):
    """The flyer's bottom edge sits in the band between crouched and standing heads."""
    player, flyer_lane, _ = _setup(config)
    flyer = flyer_lane.launch_flyer().rect

    standing = player.hitbox()
    _crouch(player, monkeypatch)
    crouched = player.hitbox()

    assert _y_overlap(flyer, standing) >= 5, "Clearly hits a standing player"
    assert _y_overlap(flyer, crouched) <= -5, "Clearly misses a crouched player"


def test_flight_altitude_is_midway_between_heads(config):
    """Equal margin above the crouched head and into the standing head."""
    player_y, _ = _game_geometry(config)
    player_config = PlayerConfig.from_dict(config, 640.0, player_y)
    feet = player_y + player_config.radius
    bottom = flying_lava_bottom_y(player_config)
    into_standing = bottom - (feet - player_config.standing_height)
    above_crouch = (feet - player_config.crouching_height) - bottom
    assert abs(into_standing - above_crouch) <= 1


def test_jumping_never_clears_a_flyer(config):
    """At every point of a jump the player is still at flyer height: crouch, don't jump."""
    player, flyer_lane, _ = _setup(config)
    flyer = flyer_lane.launch_flyer().rect
    player.jump_state.start_jump()
    while player.jump_state.is_jumping:
        assert _y_overlap(flyer, player.hitbox()) > 0
        player.jump_state.advance_and_check_landed(1 / 60)


@pytest.mark.parametrize("direction", list(TravelDirection))
@pytest.mark.parametrize("x", [40.0, 640.0, 1240.0])
def test_crouching_dodges_a_full_flyer_crossing(config, monkeypatch, direction, x):
    """From either side, at either edge or the middle, crouching lets it pass."""
    player, flyer_lane, _ = _setup(config, x=x)
    flyer_lane.rng = _FixedDirection(direction)
    _crouch(player, monkeypatch)

    flyer = flyer_lane.launch_flyer()
    hit = False
    while not flyer.has_fully_left_screen(1280):
        flyer.update(1 / 60)
        hit = hit or flyer.hits_player(player)
    assert not hit


def test_standing_player_is_hit_by_a_flyer(config):
    """Without crouching, the flyer hits."""
    player, flyer_lane, _ = _setup(config)
    flyer = flyer_lane.launch_flyer()
    hit = False
    while not flyer.has_fully_left_screen(1280):
        flyer.update(1 / 60)
        hit = hit or flyer.hits_player(player)
    assert hit


# --- Never crouch and jump at once ----------------------------------------------


def test_clear_gap_outlasts_a_jump(config):
    """The pause around flyers is longer than a jump, at every difficulty."""
    player_config = PlayerConfig.from_dict(config)
    for difficulty in Difficulty:
        clear_gap = FlyingLavaConfig.from_dict(config, difficulty).clear_gap
        jump_airtime = 2 * player_config.jump_power / -player_config.gravity
        assert clear_gap > jump_airtime


def _run(player, flyer_lane, ground, seconds: float):
    """Advance every lane (flyer lane first, as in the game); yield each frame."""
    frame_dt = 1 / 60
    lanes = [flyer_lane, *ground]
    for _ in range(int(seconds / frame_dt)):
        for lane in lanes:
            lane.update(frame_dt, player)
        yield frame_dt


@pytest.mark.parametrize("difficulty", list(Difficulty))
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_flyers_and_ground_lava_are_never_on_screen_together(config, difficulty, seed):
    """With the clear gap kept either side, so a crouch never overlaps a jump."""
    player, flyer_lane, ground = _setup(config, difficulty, seed)
    player.pos.y = -10_000  # out of reach: nothing interrupts the schedule
    clear_gap = flyer_lane.config.clear_gap

    since_ground = since_flyer = float("inf")
    flyers_seen = ground_seen = 0
    for dt in _run(player, flyer_lane, ground, 120.0):
        ground_on = any(lane.lavas for lane in ground)
        flyer_on = bool(flyer_lane.flyers)
        assert not (ground_on and flyer_on)
        if flyer_on:
            assert since_ground >= clear_gap, "Flyer came too soon after ground lava"
        if ground_on:
            assert since_flyer >= clear_gap, "Ground lava came too soon after a flyer"
        since_ground = 0.0 if ground_on else since_ground + dt
        since_flyer = 0.0 if flyer_on else since_flyer + dt
        flyers_seen += flyer_on
        ground_seen += ground_on
    assert flyers_seen > 0 and ground_seen > 0, "Both kinds of lava actually appear"


def test_ground_lanes_wait_while_a_flyer_is_due(config):
    """Once a flyer is due, no new ground lava spawns until it has been and gone."""
    player, flyer_lane, ground = _setup(config)
    flyer_lane.flyer_cycle.next_flyer_in = 0.0
    for lane in ground:
        lane.spawn_timer.remaining = 0.0  # due immediately, but held

    for _ in _run(player, flyer_lane, ground, 0.5):
        pass
    assert flyer_lane.flyer_cycle.phase in (
        FlyingLavaPhase.WAITING,
        FlyingLavaPhase.FLYING,
    )
    assert all(lane.spawns_paused and not lane.lavas for lane in ground)


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_cycle_returns_ground_lava_after_a_flyer(config, difficulty):
    """GROUND -> WAITING -> FLYING -> COOLDOWN -> GROUND, then ground lava resumes."""
    player, flyer_lane, ground = _setup(config, difficulty)
    player.pos.y = -10_000
    flyer_lane.flyer_cycle.next_flyer_in = 0.0
    phases = []
    for _ in _run(player, flyer_lane, ground, 10.0):
        if not phases or phases[-1] != flyer_lane.flyer_cycle.phase:
            phases.append(flyer_lane.flyer_cycle.phase)
    assert phases[:4] == [
        FlyingLavaPhase.WAITING,
        FlyingLavaPhase.FLYING,
        FlyingLavaPhase.COOLDOWN,
        FlyingLavaPhase.GROUND,
    ]


def _bot_step(player: Player, flyer_lane: FlyingLavaLane, ground: list[GroundLavaLane]):
    """A careful player: crouch for nearby flyers, jump ground lava on time."""
    hitbox = player.hitbox()
    crouch = (
        any(_gap_to(flyer, hitbox) < 120 for flyer in flyer_lane.flyers)
        and not player.jump_state.is_jumping
    )

    peak = player.config.jump_power / -player.config.gravity
    for lava in (lava for lane in ground for lava in lane.lavas):
        cross_time = (hitbox.width + lava.rect.width) / abs(lava.velocity)
        time_to_contact = _gap_to(lava, hitbox) / abs(lava.velocity)
        if 0 <= time_to_contact <= peak - cross_time / 2 and not crouch:
            player.jump_state.start_jump()
    return crouch


def _gap_to(lava: LavaCharacter, hitbox: pygame.Rect) -> float:
    """Pixels until the lava's leading edge reaches the hitbox (negative: touching)."""
    if lava.direction == TravelDirection.LEFT_TO_RIGHT:
        return hitbox.left - lava.rect.right
    return lava.rect.left - hitbox.right


@pytest.mark.parametrize(
    "scenario",
    list(
        itertools.product([200.0, 640.0, 1080.0], list(TravelDirection), [0, 1], [0, 1])
    ),
    ids=lambda s: f"x{int(s[0])}-flyer{s[1].name}-before{s[2]}-after{s[3]}",
)
def test_jump_then_crouch_then_jump_is_always_possible(config, monkeypatch, scenario):
    """Ground lava, then a flyer, then ground lava again as soon as allowed: a
    careful player clears all three without being hit, near either side or in
    the middle. (Right against an edge, ground lava appears already touching
    the player, flyer or not, so those spots aren't used.)"""
    x, flyer_from, before, after = scenario
    player, flyer_lane, ground = _setup(config, Difficulty.HARD, x=x)
    flyer_lane.rng = _FixedDirection(flyer_from)
    for lane in ground:
        lane.spawn_timer.remaining = 999.0  # only the lava this test spawns
    ground[before].spawn_next_lava()  # the tallest types come up in HARD's cycle
    flyer_lane.flyer_cycle.next_flyer_in = 0.0  # flyer due straight away

    held: set[int] = set()
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: _held_keys(*held))
    after_spawned = False
    dt = 1 / 60
    flyer_seen = False
    for _ in range(int(15 / dt)):  # 15 seconds
        held.clear()
        if _bot_step(player, flyer_lane, ground):
            held.add(pygame.K_s)
        player.update(dt)
        for lane in (flyer_lane, *ground):
            lane.update(dt, player)
        flyer_seen = flyer_seen or bool(flyer_lane.flyers)
        if (
            flyer_seen
            and not after_spawned
            and flyer_lane.flyer_cycle.phase == FlyingLavaPhase.GROUND
        ):
            ground[after].spawn_timer.remaining = 0.0  # next ground lava at once
            after_spawned = ground[after].lavas != [] or after_spawned
        assert not any(
            lane.hits_player(player) for lane in (flyer_lane, *ground)
        ), f"Hit at phase {flyer_lane.flyer_cycle.phase}"
    assert flyer_seen and after_spawned, "The test got through all three hazards"


# --- Mobile ---------------------------------------------------------------------


def test_flyers_come_on_mobile_too(config):
    """Phones can crouch, so flyers cross and hold ground lava back as on desktop."""
    player, flyer_lane, ground = _setup(config, Difficulty.HARD, is_mobile=True)
    player.pos.y = -10_000  # out of reach: nothing interrupts the schedule
    flyers_seen = ground_held = False
    for _ in _run(player, flyer_lane, ground, 60.0):
        flyers_seen = flyers_seen or bool(flyer_lane.flyers)
        ground_held = ground_held or all(lane.spawns_paused for lane in ground)
    assert flyers_seen and ground_held


def test_switching_to_mobile_mid_flight_keeps_the_flyer(config):
    """If touch mode starts mid-game, the flyer carries on crossing."""
    player, flyer_lane, _ = _setup(config)
    flyer_lane.flyer_cycle.enter_phase(FlyingLavaPhase.FLYING)
    flyer = flyer_lane.launch_flyer()

    player.switch_to_touch_controls()
    flyer_lane.update(1 / 60, player)
    assert flyer_lane.flyers == [flyer]
    assert flyer_lane.flyer_cycle.phase == FlyingLavaPhase.FLYING


def test_holding_the_crouch_touch_dodges_a_flyer(config, monkeypatch):
    """On mobile, a finger held in the crouch zone lets a flyer pass."""
    monkeypatch.setattr(pygame.key, "get_pressed", _held_keys)
    player, flyer_lane, _ = _setup(config, is_mobile=True)
    player.handle_gameplay_input(
        pygame.event.Event(pygame.FINGERDOWN, x=0.9, y=0.9, finger_id=0)
    )
    player.update(0.0)
    assert player.is_crouching

    flyer = flyer_lane.launch_flyer()
    hit = False
    while not flyer.has_fully_left_screen(1280):
        flyer.update(1 / 60)
        hit = hit or flyer.hits_player(player)
    assert not hit


# --- Game loop ------------------------------------------------------------------


def test_flyer_hit_costs_a_life_and_clears_everything(config):
    """Being hit by a flyer works like any lava hit."""
    player, flyer_lane, ground = _setup(config)
    flyer = flyer_lane.launch_flyer()
    flyer.x = player.pos.x - flyer.rect.width / 2
    flyer.rect.x = int(flyer.x)
    ground[0].spawn_next_lava()
    state = {**create_initial_game_state(), "phase": "PLAYING"}

    lives = player.lives
    update_game_frame(state, player, [flyer_lane, *ground], 1280.0)
    assert player.lives == lives - 1
    assert not flyer_lane.flyers and not any(lane.lavas for lane in ground)
    assert flyer_lane.flyer_cycle.phase == FlyingLavaPhase.GROUND


def test_flyers_freeze_while_player_is_hurt(config):
    """Like ground lava, flyers stop while the player recovers."""
    player, flyer_lane, _ = _setup(config)
    flyer = flyer_lane.launch_flyer()
    start = flyer.x
    player.hurt_state.start_hurt_flash()
    flyer_lane.update(1.0, player)
    assert flyer.x == start


def test_game_creates_the_flyer_lane_first(config):
    """The flyer lane updates before the ground lanes so its hold applies at once."""
    _, flyer_lane, ground = _setup(config)
    assert isinstance(flyer_lane, FlyingLavaLane)
    assert [lane.direction for lane in ground] == list(TravelDirection)
    assert flyer_lane.ground_lanes == ground


def test_flyers_are_drawn_in_front_of_the_player(config):
    """A flyer over the player's head is visible, not hidden behind them."""
    player, flyer_lane, ground = _setup(config)
    flyer = flyer_lane.launch_flyer()
    flyer.x = player.pos.x - flyer.rect.width / 2
    flyer.rect.x = int(flyer.x)
    state = {**create_initial_game_state(), GameStateKey.DIFFICULTY: Difficulty.HARD}
    state["phase"] = "PLAYING"
    screen = pygame.display.get_surface()

    scene = SceneryAndOverlays(VolcanoBackdrop(screen.get_size(), 360), StartScreen())
    draw_game_frame(screen, state, player, [flyer_lane, *ground], scene)
    point = (flyer.rect.centerx, flyer.rect.bottom - 3)  # body, over the head
    expected = flyer.animation.get_current_frame().get_at(
        (point[0] - flyer.rect.x, point[1] - flyer.rect.y)
    )
    assert screen.get_at(point)[:3] == expected[:3]


# --- Settings and art -----------------------------------------------------------


def test_harder_difficulties_send_flyers_more_often(config):
    """Gaps between flyers shrink from EASY to HARD."""
    easy, mid, hard = (FlyingLavaConfig.from_dict(config, d) for d in Difficulty)
    assert easy.min_gap > mid.min_gap > hard.min_gap
    assert easy.max_gap > mid.max_gap > hard.max_gap


def test_flyer_settings_fall_back_to_defaults():
    """Without flyer_* settings the built-in defaults apply."""
    assert FlyingLavaConfig.from_dict({}) == FlyingLavaConfig()


def test_set_difficulty_switches_flyer_settings(config):
    """Choosing a difficulty swaps in its flyer settings and starts over."""
    _, flyer_lane, _ = _setup(config, Difficulty.EASY)
    flyer_lane.launch_flyer()
    flyer_lane.set_difficulty(Difficulty.HARD)
    assert flyer_lane.config == FlyingLavaConfig.from_dict(config, Difficulty.HARD)
    assert not flyer_lane.flyers
    assert flyer_lane.flyer_cycle.phase == FlyingLavaPhase.GROUND


def test_every_flyer_animates_and_faces_its_direction(config):
    """Each flying character moves between frames; right-to-left ones are mirrored."""
    _, flyer_lane, _ = _setup(config)
    rotation = flyer_lane.type_rotation
    for index, lava_type in enumerate(rotation.types):
        left_frames = rotation.frames_for_type(index, flip=False)
        right_frames = rotation.frames_for_type(index, flip=True)
        sizes = {f.get_size() for f in left_frames}
        assert sizes == {(lava_type.width, lava_type.height)}, lava_type.name
        as_bytes = [pygame.image.tobytes(f, "RGBA") for f in left_frames]
        assert len(set(as_bytes)) > 1, f"{lava_type.name} animates"
        for left, right in zip(left_frames, right_frames):
            mirrored = pygame.transform.flip(left, True, False)
            assert pygame.image.tobytes(right, "RGBA") == pygame.image.tobytes(
                mirrored, "RGBA"
            )


def test_config_has_several_flying_characters(config):
    """The winged magma plus the four flying characters, each its own art."""
    types = FlyingLavaConfig.from_dict(config).types
    assert len(types) == 5
    assert len({t.name for t in types}) == 5
    assert any(t.has_drawn_on_wings and t.art is LavaArt.MAGMA for t in types)


def test_flyers_from_either_side_fly_at_the_same_height(config):
    """Left- and right-entering flyers share the flight path's bottom edge."""
    _, flyer_lane, _ = _setup(config)
    bottoms = {
        direction: flyer_lane.spawner.spawn_next_character(400.0, direction).rect.bottom
        for direction in TravelDirection
    }
    assert len(set(bottoms.values())) == 1
    assert bottoms[TravelDirection.LEFT_TO_RIGHT] == flyer_lane.flight_path.anchor_y


def test_flyers_take_turns(config):
    """Consecutive flyers are different characters, cycling through them all."""
    _, flyer_lane, _ = _setup(config)
    count = len(flyer_lane.type_rotation.types)
    names = [flyer_lane.launch_flyer().lava_type.name for _ in range(count * 2)]
    assert len(set(names[:count])) == count
    assert names[:count] == names[count:]


def test_every_flyer_hits_standing_and_misses_crouching(config, monkeypatch):
    """Whatever the character, its bottom edge sits in the head band."""
    player, flyer_lane, _ = _setup(config)
    standing = player.hitbox()
    _crouch(player, monkeypatch)
    crouched = player.hitbox()
    for _ in flyer_lane.type_rotation.types:
        flyer = flyer_lane.launch_flyer().rect
        assert _y_overlap(flyer, standing) >= 5, flyer
        assert _y_overlap(flyer, crouched) <= -5, flyer
