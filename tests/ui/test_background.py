"""Unit tests for the 8-bit volcano backdrop and cratered ground."""

from dataclasses import replace

import pygame
import pytest

from config.configs import FlyingLavaConfig, GroundLavaConfig, VolcanoBackdropConfig
from entities.flying_lava import create_all_lava_lanes
from entities.lava import LavaTypeRotation
from entities.player import Player
from main import SceneryAndOverlays, create_initial_game_state, draw_game_frame
from ui.background import VolcanoBackdrop, VolcanoBackdropPainter
from ui.difficulty_menu import DifficultyMenu
from ui.start_screen import StartScreen

SIZE = (1280, 720)
HORIZON = 360


@pytest.fixture(name="background")
def fixture_background(config) -> VolcanoBackdrop:
    """The backdrop at the game's screen size, as main.init() builds it."""
    size = (config["screen_width"], config["screen_height"])
    assert size == SIZE
    return VolcanoBackdrop(size, size[1] // 2)


def _luminance(color) -> float:
    """WCAG relative luminance of an RGB colour."""

    def channel(value: int) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = color[:3]
    return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)


def _contrast(first, second) -> float:
    light, dark = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _distance(first, second) -> float:
    return sum((a - b) ** 2 for a, b in zip(first[:3], second[:3])) ** 0.5


def _average_color(surface: pygame.Surface, area: pygame.Rect | None = None):
    """Mean colour of the opaque pixels in area (default: the whole surface)."""
    area = area or surface.get_rect()
    totals, count = [0, 0, 0], 0
    for x in range(area.left, area.right):
        for y in range(area.top, area.bottom):
            color = surface.get_at((x, y))
            if color.a > 200:
                totals = [t + c for t, c in zip(totals, color[:3])]
                count += 1
    return tuple(t / count for t in totals)


def _colors_in(surface: pygame.Surface, area: pygame.Rect, step: int = 4) -> set:
    return {
        tuple(surface.get_at((x, y)))[:3]
        for x in range(area.left, area.right, step)
        for y in range(area.top, area.bottom, step)
    }


# --- Pixel-art look -----------------------------------------------------------


def test_fills_the_screen(background):
    """One blit covers the whole screen."""
    assert background.surface.get_size() == SIZE


def test_every_art_pixel_is_a_solid_block(background):
    """Chunky 8-bit pixels: each pixel_scale x pixel_scale block is one colour."""
    scale = background.config.pixel_scale
    small = (SIZE[0] // scale, SIZE[1] // scale)
    sampled = pygame.Surface(small)
    for x in range(small[0]):
        for y in range(small[1]):
            sampled.set_at((x, y), background.surface.get_at((x * scale, y * scale)))
    rebuilt = pygame.transform.scale(sampled, SIZE)
    assert pygame.image.tobytes(rebuilt, "RGB") == pygame.image.tobytes(
        background.surface, "RGB"
    )


def test_uses_a_small_palette(background):
    """Retro art uses a handful of colours, not smooth gradients."""
    colors = _colors_in(background.surface, background.surface.get_rect())
    assert len(colors) <= 32


@pytest.mark.usefixtures("config")
def test_same_scene_every_time():
    """A fixed seed: the backdrop doesn't change between runs."""
    first, second = VolcanoBackdrop(SIZE, HORIZON), VolcanoBackdrop(SIZE, HORIZON)
    assert pygame.image.tobytes(first.surface, "RGB") == pygame.image.tobytes(
        second.surface, "RGB"
    )


def test_seed_rearranges_the_scene(background):
    """Changing the seed moves the craters and embers."""
    other = VolcanoBackdrop(SIZE, HORIZON, replace(VolcanoBackdropConfig(), seed=99))
    assert pygame.image.tobytes(other.surface, "RGB") != pygame.image.tobytes(
        background.surface, "RGB"
    )


# --- Volcano sky --------------------------------------------------------------


def test_sky_is_dark_and_ground_is_light(background):
    """A night-dark sky over the horizon, ash-light ground below it."""
    sky = _average_color(background.surface, pygame.Rect(0, 0, 1280, HORIZON))
    ground = _average_color(background.surface, pygame.Rect(0, HORIZON, 1280, 360))
    assert _luminance(sky) < 0.05
    assert _luminance(ground) > 0.15


def test_sky_glows_towards_the_horizon(background):
    """The sky warms from the top down, like light from the lava below."""
    top = background.surface.get_at((640, 2))
    low = background.surface.get_at((640, HORIZON - 30))
    assert low.r > top.r


def test_volcanoes_pour_lava(background):
    """Molten orange appears in the sky: the volcanoes' craters and streams."""
    sky = background.config.sky
    sky_colors = _colors_in(background.surface, pygame.Rect(0, 0, 1280, HORIZON))
    assert sky.lava in sky_colors and sky.lava_hot in sky_colors
    assert sky.volcano in sky_colors and sky.smoke in sky_colors


def test_menu_text_stays_readable(background):
    """No bright lava behind the menu: white text keeps strong contrast."""
    area = pygame.Rect(background.config.text_area)
    worst = min(
        _contrast((255, 255, 255), color)
        for color in _colors_in(background.surface, area, step=2)
    )
    assert worst >= 7


@pytest.mark.usefixtures("config")
def test_menu_text_area_fits_the_menu():
    """The calm area covers the menu's toggle, title, buttons, hints and START."""
    screen = StartScreen()
    area = pygame.Rect(VolcanoBackdropConfig().text_area)
    buttons = [
        *screen.mode_toggle.button_rects(SIZE[0]),
        *DifficultyMenu().buttons.button_rects(SIZE[0]),
        *screen.lobby_panel.buttons.button_rects(SIZE[0]),
    ]
    for rect in buttons:
        assert area.contains(rect)
    assert area.top < screen.config.layout.title_y
    assert area.bottom > screen.config.layout.controls_y


# --- Cratered ground ----------------------------------------------------------


def test_ground_has_craters(background):
    """Dark crater bowls, lit rims, and a few with molten glow."""
    ground = background.config.ground
    colors = _colors_in(background.surface, pygame.Rect(0, HORIZON, 1280, 360), step=2)
    assert {ground.crater, ground.crater_floor, ground.rim, ground.glow} <= colors


def test_craters_stay_on_the_ground(background):
    """Nothing from the ground spills up into the sky."""
    ground = background.config.ground
    sky_colors = _colors_in(
        background.surface, pygame.Rect(0, 0, 1280, HORIZON), step=2
    )
    assert not {ground.crater, ground.crater_floor, ground.rim} & sky_colors


@pytest.mark.usefixtures("config")
def test_craters_shrink_towards_the_horizon():
    """Perspective: far craters (near the horizon) are smaller than near ones."""
    painter = VolcanoBackdropPainter((320, 180), 90, VolcanoBackdropConfig())
    painter.paint_ground()
    painted = []
    painter.paint_crater = lambda bounds, molten: painted.append(bounds)
    painter.paint_craters()
    assert len(painted) == VolcanoBackdropConfig().crater_count
    near = max(painted, key=lambda r: r.centery)
    far = min(painted, key=lambda r: r.centery)
    assert near.width > far.width
    assert all(r.top > 90 for r in painted)


def test_every_sprite_stands_out_from_the_ground(config):
    """The player and every lava (and the flyer) are easy to see on the ash."""
    base = VolcanoBackdropConfig().ground.base
    type_rotation = LavaTypeRotation(GroundLavaConfig.from_dict(config).types)
    for index, lava_type in enumerate(type_rotation.types):
        color = _average_color(type_rotation.frames_for_type(index, False)[0])
        assert _distance(color, base) >= 80, lava_type.name

    flyers = LavaTypeRotation(FlyingLavaConfig.from_dict(config).types)
    for index, lava_type in enumerate(flyers.types):
        color = _average_color(flyers.frames_for_type(index, False)[0])
        assert _distance(color, base) >= 80, lava_type.name

    player = Player(640.0, 478.0, config)
    assert _contrast(_average_color(player.animation.get_current_frame()), base) >= 3


# --- In the game --------------------------------------------------------------


def test_game_draws_the_backdrop_first(config, background):
    """main.draw paints the backdrop under the player and lava."""
    player = Player(640.0, 478.0, config)
    lanes = create_all_lava_lanes(1280, 525.0, player.config, config)
    screen = pygame.display.get_surface()
    state = {**create_initial_game_state(), "phase": "PLAYING"}

    screen.fill((0, 0, 0))
    draw_game_frame(
        screen, state, player, lanes, SceneryAndOverlays(background, StartScreen())
    )
    for point in [(5, 700), (1275, 700), (640, 40), (100, 300)]:
        assert screen.get_at(point) == background.surface.get_at(point)
    assert screen.get_at((640, 478)) != background.surface.get_at((640, 478))
