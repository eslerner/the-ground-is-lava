"""Unit tests for a runner's pose: taking it, drawing from it, sending it."""

import pygame
import pytest

from entities.player import Player
from entities.pose import PlayerPose


@pytest.fixture(name="player")
def fixture_player(config) -> Player:
    """A player standing at the spawn point."""
    return Player(640.0, 478.0, config)


def test_pose_reports_position_and_animation(player):
    """The pose follows the player's position, jump and animation."""
    player.pos.x = 123.456
    player.jump_state.z = 40.04
    player.animation.facing_right = False
    player.animation.frame_index = 5
    assert player.current_pose() == PlayerPose(
        x=123.5, z=40.0, crouching=False, facing_right=False, frame=5, visible=True
    )


def test_pose_is_hidden_on_the_off_beat_of_the_hurt_flash(player):
    """While hurt and flashing off, the runner is not shown."""
    player.hurt_state.start_hurt_flash()
    assert player.current_pose().visible
    player.hurt_state.flash_visible = False
    assert not player.current_pose().visible


def test_pose_round_trips_as_a_dict():
    """to_json_dict gives every field, ready for JSON."""
    pose = PlayerPose(x=1.5, z=2.0, crouching=True, facing_right=False, frame=3)
    assert pose.to_json_dict() == {
        "x": 1.5,
        "z": 2.0,
        "crouching": True,
        "facing_right": False,
        "frame": 3,
        "visible": True,
    }


def test_rect_stands_on_the_ground_raised_by_the_jump():
    """Feet on the ground line minus the jump height, centred on x."""
    frame = pygame.Surface((40, 60))
    rect = PlayerPose(x=100.0, z=30.0).sprite_rect_on_ground(frame, 500.0)
    assert rect.midbottom == (100, 470)


def test_ground_line_is_under_the_spawn_point(player):
    """ground_y is where the player's feet rest."""
    assert player.ground_y == player.config.spawn_pos.y + player.config.radius


def test_sprite_frames_by_crouch_facing_and_index(player):
    """PlayerSpriteFrames.frame_for picks the right surface, wrapping the index."""
    sprites = player.animation.sprites
    assert (
        sprites.frame_for(crouching=True, facing_right=True, index=4)
        is sprites.crouch_right[4]
    )
    assert (
        sprites.frame_for(crouching=True, facing_right=False, index=0)
        is sprites.crouch_left[0]
    )
    assert (
        sprites.frame_for(crouching=False, facing_right=False, index=2)
        is sprites.walk_left[2]
    )
    count = len(sprites.walk_right)
    assert sprites.frame_for(crouching=False, facing_right=True, index=count + 1) is (
        sprites.walk_right[1]
    )


def _lit(screen: pygame.Surface, area: pygame.Rect) -> bool:
    return any(
        screen.get_at((x, y))[:3] != (0, 0, 0)
        for x in range(area.left, area.right, 2)
        for y in range(area.top, area.bottom, 2)
    )


def test_player_is_drawn_from_its_pose(player):
    """Visible: the frame lands on the pose's rect. Flashing off: nothing."""
    screen = pygame.display.get_surface()
    frame = player.animation.get_current_frame()
    area = (
        player.current_pose()
        .sprite_rect_on_ground(frame, player.ground_y)
        .clip(screen.get_rect())
    )

    screen.fill((0, 0, 0))
    player.draw(screen)
    assert _lit(screen, area)

    screen.fill((0, 0, 0))
    player.hurt_state.start_hurt_flash()
    player.hurt_state.flash_visible = False
    player.draw(screen)
    assert not _lit(screen, area)


def test_crouch_walk_cycles_frames_and_rests_on_the_still_crouch(player):
    """Moving while crouched loops the crouch-walk frames; stopping shows the still crouch."""
    anim = player.animation
    cycle = anim.sprites.moving_frame_indices(crouching=True)
    assert len(cycle) >= 2 and 0 not in cycle

    anim.update(0.0, 0, is_crouching=True)
    assert anim.frame_index == 0
    assert anim.get_current_frame() is anim.sprites.crouch_right[0]

    seen = set()
    for _ in range(len(cycle) * 2):
        anim.update(anim.frame_timer.frame_duration, 1, is_crouching=True)
        seen.add(anim.frame_index)
    assert seen == set(cycle)

    anim.update(anim.frame_timer.frame_duration, 1, is_crouching=False)
    assert anim.frame_index in anim.sprites.moving_frame_indices(crouching=False)

    anim.update(0.0, 0, is_crouching=True)
    assert anim.get_current_frame() is anim.sprites.crouch_right[0]
