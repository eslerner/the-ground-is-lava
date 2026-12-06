"""Unit tests for drawing the rival's runner as a ghost."""

import pygame
import pytest

from entities.player import Player
from entities.pose import PlayerPose
from ui.rival_ghost import RivalGhost


@pytest.fixture(name="player")
def fixture_player(config) -> Player:
    """A player, for its sprites and ground line."""
    return Player(640.0, 478.0, config)


def test_first_pose_is_shown_as_is():
    """With nothing shown yet, the ghost appears right where the rival is."""
    ghost = RivalGhost()
    ghost.glide_toward_pose(PlayerPose(x=300.0, z=40.0), 0.016)
    assert ghost.displayed_pose == PlayerPose(x=300.0, z=40.0)


def test_ghost_glides_towards_new_poses():
    """Between updates the ghost moves part of the way, then arrives."""
    ghost = RivalGhost()
    ghost.glide_toward_pose(PlayerPose(x=100.0), 0.0)
    ghost.glide_toward_pose(
        PlayerPose(x=200.0, z=60.0, crouching=True, frame=3), 1 / 60
    )
    shown = ghost.displayed_pose
    assert 100.0 < shown.x < 200.0 and 0.0 < shown.z < 60.0
    assert shown.crouching and shown.frame == 3, "Animation snaps to the new pose"
    ghost.glide_toward_pose(PlayerPose(x=200.0, z=60.0), 1.0)
    assert ghost.displayed_pose.x == 200.0 and ghost.displayed_pose.z == 60.0


def test_no_rival_hides_the_ghost():
    """None (rival out or gone) clears the ghost."""
    ghost = RivalGhost()
    ghost.glide_toward_pose(PlayerPose(x=100.0), 0.0)
    ghost.glide_toward_pose(None, 0.016)
    assert ghost.displayed_pose is None


def _drawn_pixels(screen: pygame.Surface, area: pygame.Rect) -> int:
    return pygame.mask.from_threshold(
        screen.subsurface(area), (0, 0, 0), (1, 1, 1, 255)
    ).count()


def test_ghost_is_drawn_see_through_and_tinted(player):
    """The ghost stands on the ground line, faint and blue-ish."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    ghost = RivalGhost()
    ghost.glide_toward_pose(PlayerPose(x=300.0), 0.0)
    ghost.draw(screen, player.animation.sprites, player.ground_y)
    frame = ghost._frames[(False, True, 0)]  # pylint: disable=protected-access
    rect = PlayerPose(x=300.0).sprite_rect_on_ground(frame, player.ground_y)
    assert rect.bottom == int(player.ground_y)
    area = rect.clip(screen.get_rect())
    pixels = [
        screen.get_at((x, y))
        for x in range(area.left, area.right, 3)
        for y in range(area.top, area.bottom, 3)
    ]
    lit = [p for p in pixels if p[:3] != (0, 0, 0)]
    assert lit, "Something was drawn"
    assert max(p.b for p in lit) > max(p.r for p in lit), "Tinted blue"
    assert max(p.b for p in lit) < 255 * 0.8, "See-through"


@pytest.mark.parametrize("pose", [None, PlayerPose(x=300.0, visible=False)])
def test_hidden_ghost_draws_nothing(player, pose):
    """No rival, or the off-beat of their hurt flash: nothing is drawn."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    ghost = RivalGhost()
    ghost.glide_toward_pose(pose, 0.0)
    ghost.draw(screen, player.animation.sprites, player.ground_y)
    assert _drawn_pixels(screen, screen.get_rect()) == 1280 * 720


def test_each_frame_is_tinted_only_once(player):
    """Frames are cached by crouch, facing and index."""
    screen = pygame.display.get_surface()
    ghost = RivalGhost()
    for pose in [
        PlayerPose(x=300.0),
        PlayerPose(x=310.0),
        PlayerPose(x=320.0, frame=2),
    ]:
        ghost.glide_toward_pose(pose, 1.0)
        ghost.draw(screen, player.animation.sprites, player.ground_y)
    assert set(ghost._frames) == {  # pylint: disable=protected-access
        (False, True, 0),
        (False, True, 2),
    }
