"""Unit tests for Lava hazard collision mechanics."""

import os

import pygame
import pytest

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

from configs import load_config
from data_structs import StateKeys
from event_handler import handle_events
from lava import Lava
from main import create_lavas, update
from player import Player


def test_lava_collision_reduces_lives():
    """Verify that when active lava collides with a ground-level player, a life is lost."""
    pygame.init()
    pygame.display.set_mode((1, 1))  # Required for .convert_alpha() in HeadsUpDisplay
    config = load_config()

    screen_width = config.get("screen_width", 1280)
    ground_y = 360.0  # Center height of a 720p screen

    player = Player(640.0, ground_y, config)
    lava = Lava(screen_width, ground_y, config)

    # Force lava to be active and positioned directly on top of the player
    lava.active = True
    lava.x = player.pos.x - (lava.config.width / 2)
    lava.rect.topleft = (int(lava.x), int(ground_y - lava.config.height))

    # Initial lives check
    initial_lives = player.hud.lives
    assert initial_lives > 0

    # Check collision and trigger player hit logic
    if lava.check_collision(player):
        player.take_hit()
        lava.reset()

    assert (
        player.hud.lives == initial_lives - 1
    ), "Player should lose 1 life upon colliding with lava"
    assert not lava.active, "Lava should deactivate and reset after a collision"


def _setup() -> tuple[dict, int]:
    """Initialize headless Pygame and return the config and screen width."""
    pygame.init()
    pygame.display.set_mode((1, 1))
    config = load_config()
    return config, config.get("screen_width", 1280)


def _game_geometry(config: dict) -> tuple[float, float]:
    """Return (player_y, lava_ground_y) exactly as main.init() lays them out."""
    center_height = config["screen_height"] / 2
    height_offset = center_height * 0.33
    return center_height + height_offset, center_height + height_offset * 1.3


def _player_hitbox(player: Player) -> pygame.Rect:
    """Mirror the player rect used by Lava.check_collision."""
    radius = player.config.radius
    return pygame.Rect(
        player.pos.x - radius,
        player.pos.y - player.jump.z - radius,
        radius * 2,
        radius * 2,
    )


def _y_ranges_overlap(a: pygame.Rect, b: pygame.Rect) -> bool:
    return a.top < b.bottom and b.top < a.bottom


def _spawn(lava: Lava, player: Player) -> None:
    """Advance the lava past its spawn delay so it becomes active."""
    lava.update(lava.config.spawn_delay, player)
    assert lava.active


def test_invalid_direction_raises():
    """Only 1 (left-to-right) and -1 (right-to-left) are valid directions."""
    config, screen_width = _setup()
    with pytest.raises(ValueError):
        Lava(screen_width, 360.0, config, direction=0)


def test_left_to_right_lava_spawns_left_and_moves_right():
    """The original lava still enters from the left edge and travels right."""
    config, screen_width = _setup()
    player = Player(640.0, 360.0, config)
    lava = Lava(screen_width, 360.0, config)

    assert lava.direction == Lava.LEFT_TO_RIGHT
    assert lava.x < 0, "Waiting lava should sit off-screen to the left"

    _spawn(lava, player)
    assert lava.x == -lava.config.width

    start_x = lava.x
    lava.update(0.1, player)
    assert lava.x > start_x


def test_right_to_left_lava_spawns_right_and_moves_left():
    """Right-to-left lava enters from the right edge and travels left."""
    config, screen_width = _setup()
    player = Player(640.0, 360.0, config)
    lava = Lava(screen_width, 360.0, config, Lava.RIGHT_TO_LEFT)

    assert lava.x > screen_width, "Waiting lava should sit off-screen to the right"

    _spawn(lava, player)
    assert lava.x == screen_width
    assert lava.rect.left == screen_width

    lava.update(0.1, player)
    assert lava.x == pytest.approx(screen_width - lava.config.speed * 0.1)
    assert lava.rect.x == int(lava.x)


def test_right_to_left_lava_resets_after_leaving_left_edge():
    """Once fully past the left edge, right-to-left lava resets for another pass."""
    config, screen_width = _setup()
    player = Player(640.0, 360.0, config)
    lava = Lava(screen_width, 360.0, config, Lava.RIGHT_TO_LEFT)
    _spawn(lava, player)

    # Still partially visible: right edge has not crossed x=0 yet.
    lava.x = 1.0 - lava.config.width
    lava.update(0.0, player)
    assert lava.active

    lava.x = -lava.config.width + 1.0
    lava.update(1.0, player)
    assert not lava.active
    assert lava.x > screen_width
    assert lava.spawn_timer == lava.config.spawn_delay


def test_right_to_left_lava_frames_are_mirrored():
    """Right-to-left lava draws mirrored frames so it faces its travel direction."""
    config, screen_width = _setup()
    left = Lava(screen_width, 360.0, config, Lava.LEFT_TO_RIGHT)
    right = Lava(screen_width, 360.0, config, Lava.RIGHT_TO_LEFT)

    for left_frame, right_frame in zip(
        left.anim.sprites.frames, right.anim.sprites.frames
    ):
        expected = pygame.transform.flip(left_frame, True, False)
        assert right_frame.get_size() == left_frame.get_size()
        assert pygame.image.tobytes(right_frame, "RGBA") == pygame.image.tobytes(
            expected, "RGBA"
        )


def test_create_lavas_has_one_lava_per_direction():
    """The game spawns one lava from each side of the screen."""
    config, screen_width = _setup()
    _, lava_ground_y = _game_geometry(config)
    lavas = create_lavas(screen_width, lava_ground_y, config)

    assert [lava.direction for lava in lavas] == [
        Lava.LEFT_TO_RIGHT,
        Lava.RIGHT_TO_LEFT,
    ]
    assert lavas[0].rect.bottom == int(lava_ground_y)


def test_lava_lanes_do_not_overlap_but_both_reach_player():
    """Lanes never share y-space, yet each overlaps a grounded player's hitbox."""
    config, screen_width = _setup()
    player_y, lava_ground_y = _game_geometry(config)
    player = Player(640.0, player_y, config)
    left_lava, right_lava = create_lavas(screen_width, lava_ground_y, config)

    assert not _y_ranges_overlap(left_lava.rect, right_lava.rect)

    hitbox = _player_hitbox(player)
    assert _y_ranges_overlap(left_lava.rect, hitbox)
    assert _y_ranges_overlap(right_lava.rect, hitbox)


def test_right_to_left_lava_hits_grounded_player_but_not_jumping_player():
    """A grounded player is hit by the new lane; a jumping player clears it."""
    config, screen_width = _setup()
    player_y, lava_ground_y = _game_geometry(config)
    player = Player(640.0, player_y, config)
    _, right_lava = create_lavas(screen_width, lava_ground_y, config)

    right_lava.active = True
    right_lava.x = player.pos.x - right_lava.config.width / 2
    right_lava.rect.x = int(right_lava.x)
    assert right_lava.check_collision(player)

    player.jump.trigger()
    player.jump.update(0.1)
    assert player.jump.z > 0
    assert not right_lava.check_collision(player)


def test_main_update_right_lava_hit_costs_life_and_resets_only_that_lava():
    """In the game loop, the right-to-left lava damages the player like the original."""
    config, screen_width = _setup()
    player_y, lava_ground_y = _game_geometry(config)
    player = Player(640.0, player_y, config)
    left_lava, right_lava = create_lavas(screen_width, lava_ground_y, config)

    left_lava.active = True
    left_lava.x = 0.0
    left_lava.rect.x = 0
    right_lava.active = True
    right_lava.x = player.pos.x - right_lava.config.width / 2
    right_lava.rect.x = int(right_lava.x)

    state = {StateKeys.RUNNING: True, StateKeys.DT: 0.0, "phase": "PLAYING"}
    initial_lives = player.lives
    update(state, player, [left_lava, right_lava], float(screen_width))

    assert player.lives == initial_lives - 1
    assert not right_lava.active, "The lava that hit the player resets"
    assert left_lava.active, "The other lava keeps moving"


def test_restart_resets_every_lava():
    """Restarting after Game Over sends every lava back to its entry side."""
    config, screen_width = _setup()
    player = Player(640.0, 360.0, config)
    lavas = create_lavas(screen_width, 400.0, config)
    for lava in lavas:
        _spawn(lava, player)

    player.hud.lives = 0
    player.hud.trigger_game_over()
    player.hud.game_over_timer = 0.0
    state = {StateKeys.RUNNING: True, StateKeys.DT: 0.0, "phase": "GAME_OVER"}

    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    handle_events(state, player, lavas)

    assert state["phase"] == "PLAYING"
    assert all(not lava.active for lava in lavas)
    assert lavas[0].x < 0
    assert lavas[1].x > screen_width
