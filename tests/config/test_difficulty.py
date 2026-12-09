"""Unit tests for difficulty settings and the difficulty selection menu."""

import os
import random

import pygame
import pytest

# Run Pygame in headless mode (no physical display required)
os.environ["SDL_VIDEODRIVER"] = "dummy"

import main
from config.configs import (
    ButtonRowStyle,
    GroundLavaConfig,
    StartMenuConfig,
    StartMenuKeyBindings,
    StartMenuLayout,
)
from config.data_structs import Difficulty, GameStateKey
from controls.event_handler import is_start_menu_visible, process_pygame_events
from entities.lava import create_ground_lava_lanes
from entities.player import Player
from main import SceneryAndOverlays, create_initial_game_state, draw_game_frame
from network.match import TwoPlayerMatch
from network.page_bridge import WebPageMessenger
from ui.background import VolcanoBackdrop
from ui.difficulty_menu import DifficultyMenu
from ui.start_screen import StartScreen


def _presets(config: dict) -> list[GroundLavaConfig]:
    """EASY, MID, HARD lava settings, in that order."""
    return [GroundLavaConfig.from_dict(config, d) for d in Difficulty]


def _key(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=key)


def _click(pos, *, button: int = 1, touch: bool = False) -> pygame.event.Event:
    return pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, button=button, pos=pos, touch=touch
    )


def _button_rect(menu: DifficultyMenu, difficulty: Difficulty) -> pygame.Rect:
    rects = menu.buttons.button_rects(pygame.display.get_surface().get_width())
    return rects[menu.options.index(difficulty)]


def _game(config: dict, *, is_mobile: bool = False):
    """A player, lanes, menu and state as main.init() would create them."""
    player = Player(640.0, 478.0, config, is_mobile=is_mobile)
    lanes = create_ground_lava_lanes(1280, 514.0, config, random.Random(0))
    return player, lanes, StartScreen(), create_initial_game_state()


def _send(state, player, lanes, menu, *events) -> None:
    pygame.event.clear()
    for event in events:
        pygame.event.post(event)
    process_pygame_events(state, player, lanes, menu)


# --- Difficulty settings -----------------------------------------------------


def test_menu_lists_easy_mid_hard_in_order():
    """The three difficulties, easiest first."""
    assert [d.value for d in Difficulty] == ["easy", "mid", "hard"]


def test_easier_difficulties_spawn_less_lava(config):
    """Each step down allows fewer lava at once and waits longer between them."""
    easy, mid, hard = _presets(config)
    assert easy.max_per_side < mid.max_per_side < hard.max_per_side
    assert easy.min_gap > mid.min_gap > hard.min_gap
    assert easy.max_gap > mid.max_gap > hard.max_gap


def test_easier_difficulties_leave_out_the_tallest_lava(config):
    """EASY and MID skip the tallest types; HARD uses every one."""
    easy, mid, hard = _presets(config)
    tallest = [max(t.height for t in preset.types) for preset in (easy, mid, hard)]
    assert tallest == sorted(tallest)
    assert tallest[0] < tallest[2]
    assert (
        len(easy.types) < len(mid.types) < len(hard.types) == len(config["lava_types"])
    )


def test_lava_speed_range_is_the_same_at_every_difficulty(config):
    """Slower lava would make tall lava unjumpable, so speeds don't change."""
    presets = _presets(config)
    assert len({p.speeds for p in presets}) == 1


def test_lava_speeds_vary_between_a_slowest_and_fastest(config):
    """The shipped config gives lava a real spread of speeds."""
    speeds = GroundLavaConfig.from_dict(config).speeds
    assert speeds.min_speed < speeds.max_speed


def test_lava_speed_alone_keeps_every_lava_at_one_speed():
    """Configs with only lava_speed (no min or max) keep a single speed."""
    speeds = GroundLavaConfig.from_dict({"lava_speed": 450.0}).speeds
    assert speeds.min_speed == speeds.max_speed == 450.0


def test_no_difficulty_uses_top_level_values(config):
    """Without a difficulty, only the top-level lava_* values apply."""
    assert len(GroundLavaConfig.from_dict(config).types) == len(config["lava_types"])


def test_missing_difficulty_entry_falls_back_to_top_level_values(config):
    """A config without a difficulties section still works for every level."""
    base = {k: v for k, v in config.items() if k != "difficulties"}
    for difficulty in Difficulty:
        assert GroundLavaConfig.from_dict(
            base, difficulty
        ) == GroundLavaConfig.from_dict(base)


def test_max_height_that_excludes_every_type_is_an_error(config):
    """A max height below every lava type is a config mistake, not an empty game."""
    broken = {**config, "difficulties": {"easy": {"lava_max_height": 5}}}
    with pytest.raises(ValueError):
        GroundLavaConfig.from_dict(broken, Difficulty.EASY)


# --- Lanes follow the chosen difficulty --------------------------------------


def test_set_difficulty_switches_settings_and_clears_lane(config):
    """Choosing a difficulty swaps in its settings and starts the lane fresh."""
    lanes = create_ground_lava_lanes(1280, 514.0, config, difficulty=Difficulty.HARD)
    for lane in lanes:
        lane.spawn_next_lava()

    for lane in lanes:
        lane.set_difficulty(Difficulty.EASY)

    easy = GroundLavaConfig.from_dict(config, Difficulty.EASY)
    for lane in lanes:
        assert lane.config == easy
        assert lane.spawn_timer.config == easy
        assert not lane.lavas
    assert lanes[0].type_rotation.types == easy.types


def _average_on_screen(config: dict, difficulty: Difficulty) -> float:
    """Average lava on screen over 60 simulated seconds, never hitting the player."""
    frame_dt = 1 / 60
    player = Player(640.0, -10_000, config)  # far out of reach
    lanes = create_ground_lava_lanes(
        1280, 514.0, config, random.Random(1), difficulty=difficulty
    )
    max_per_side = lanes[0].config.max_per_side
    total = 0
    frames = int(60 / frame_dt)
    for _ in range(frames):
        for lane in lanes:
            lane.update(frame_dt, player)
            assert len(lane.lavas) <= max_per_side
        total += sum(len(lane.lavas) for lane in lanes)
    return total / frames


def test_easier_difficulties_have_less_lava_on_screen(config):
    """In play, EASY shows less lava than MID, which shows less than HARD."""
    easy, mid, hard = (_average_on_screen(config, d) for d in Difficulty)
    assert easy < mid < hard


# --- Menu input --------------------------------------------------------------


@pytest.mark.usefixtures("config")
def test_menu_starts_on_mid():
    """MID is highlighted until the player picks something else."""
    assert DifficultyMenu().selected_difficulty == Difficulty.MID


@pytest.mark.usefixtures("config")
def test_arrow_and_wasd_keys_move_highlight_without_choosing():
    """Left/right (or A/D) move the highlight, stopping at either end."""
    menu = DifficultyMenu()
    assert menu.handle_event(_key(pygame.K_RIGHT)) is None
    assert menu.selected_difficulty == Difficulty.HARD
    menu.handle_event(_key(pygame.K_d))
    assert menu.selected_difficulty == Difficulty.HARD, "Stops at the last option"
    menu.handle_event(_key(pygame.K_LEFT))
    menu.handle_event(_key(pygame.K_a))
    menu.handle_event(_key(pygame.K_a))
    assert menu.selected_difficulty == Difficulty.EASY, "Stops at the first option"


@pytest.mark.parametrize("key", [pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER])
@pytest.mark.usefixtures("config")
def test_confirm_keys_choose_highlighted(key):
    """SPACE or ENTER picks the highlighted difficulty."""
    menu = DifficultyMenu()
    menu.handle_event(_key(pygame.K_LEFT))
    assert menu.handle_event(_key(key)) == Difficulty.EASY


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        (pygame.K_1, Difficulty.EASY),
        (pygame.K_2, Difficulty.MID),
        (pygame.K_3, Difficulty.HARD),
    ],
)
@pytest.mark.usefixtures("config")
def test_number_keys_choose_directly(key, expected):
    """1, 2 and 3 pick EASY, MID and HARD straight away."""
    menu = DifficultyMenu()
    assert menu.handle_event(_key(key)) == expected
    assert menu.selected_difficulty == expected


@pytest.mark.parametrize("difficulty", list(Difficulty))
@pytest.mark.usefixtures("config")
def test_clicking_a_button_chooses_it(difficulty):
    """A left click on a button picks that difficulty."""
    menu = DifficultyMenu()
    assert (
        menu.handle_event(_click(_button_rect(menu, difficulty).center)) == difficulty
    )


@pytest.mark.parametrize("difficulty", list(Difficulty))
@pytest.mark.usefixtures("config")
def test_tapping_a_button_chooses_it(difficulty):
    """A finger on a button picks it (finger positions are 0..1 of the screen)."""
    menu = DifficultyMenu()
    x, y = _button_rect(menu, difficulty).center
    event = pygame.event.Event(pygame.FINGERDOWN, x=x / 1280, y=y / 720, finger_id=0)
    assert menu.handle_event(event) == difficulty


@pytest.mark.usefixtures("config")
def test_clicks_that_should_not_choose():
    """Clicks off the buttons, right clicks and SDL's touch copies are ignored."""
    menu = DifficultyMenu()
    center = _button_rect(menu, Difficulty.EASY).center
    assert menu.handle_event(_click((5, 5))) is None
    assert menu.handle_event(_click(center, button=3)) is None
    assert menu.handle_event(_click(center, touch=True)) is None
    assert menu.selected_difficulty == Difficulty.MID


@pytest.mark.usefixtures("config")
def test_buttons_fit_above_the_ground_without_overlapping():
    """Buttons sit side by side on the dark upper half of the screen."""
    rects = DifficultyMenu().buttons.button_rects(1280)
    for left, right in zip(rects, rects[1:]):
        assert left.right < right.left
    assert rects[0].left > 0 and rects[-1].right < 1280
    assert all(rect.bottom < 360 for rect in rects)


@pytest.mark.usefixtures("config")
def test_menu_draws_title_and_highlights_selection():
    """The title is drawn and only the selected button is filled in."""
    screen = pygame.display.get_surface()
    screen.fill((0, 0, 0))
    menu = DifficultyMenu()
    menu.draw(screen, is_mobile=False)

    title_area = pygame.Rect(0, menu.config.layout.title_y - 25, 1280, 50)
    assert (
        pygame.mask.from_threshold(
            screen.subsurface(title_area), (255, 255, 255), (1, 1, 1, 255)
        ).count()
        > 0
    )

    def inside(difficulty):
        rect = _button_rect(menu, difficulty)
        return tuple(screen.get_at((rect.x + 12, rect.centery)))[:3]

    assert inside(Difficulty.MID) == menu.config.layout.difficulties.highlight_color
    assert inside(Difficulty.EASY) == (0, 0, 0)
    assert inside(Difficulty.HARD) == (0, 0, 0)


# --- Game flow ---------------------------------------------------------------


def test_start_screen_shows_menu_not_play(config):
    """The game opens on the difficulty menu, and nothing starts by itself."""
    player, lanes, menu, state = _game(config)
    assert is_start_menu_visible(state, player)
    _send(state, player, lanes, menu, _key(pygame.K_w), _key(pygame.K_a))
    assert state["phase"] == "START"


def test_space_starts_on_the_highlighted_difficulty(config):
    """SPACE still starts the game, at the highlighted difficulty (MID at first)."""
    player, lanes, menu, state = _game(config)
    _send(state, player, lanes, menu, _key(pygame.K_SPACE))
    assert state["phase"] == "PLAYING"
    assert lanes[0].config == GroundLavaConfig.from_dict(config, Difficulty.MID)


def test_choosing_easy_starts_an_easy_game(config):
    """Arrow left then ENTER starts on EASY."""
    player, lanes, menu, state = _game(config)
    _send(state, player, lanes, menu, _key(pygame.K_LEFT), _key(pygame.K_RETURN))
    assert state["phase"] == "PLAYING"
    for lane in lanes:
        assert lane.config == GroundLavaConfig.from_dict(config, Difficulty.EASY)


def test_menu_waits_for_game_over_fade_then_remembers_last_choice(config):
    """After Game Over the menu returns, pre-selected on the last difficulty."""
    player, lanes, menu, state = _game(config)
    _send(state, player, lanes, menu, _key(pygame.K_3))
    assert lanes[0].config == GroundLavaConfig.from_dict(config, Difficulty.HARD)

    state["phase"] = "GAME_OVER"
    player.hud.lives = 0
    player.hud.start_game_over_fade()
    assert not is_start_menu_visible(state, player)
    _send(state, player, lanes, menu, _key(pygame.K_1))
    assert state["phase"] == "GAME_OVER", "Ignored while GAME OVER fades"

    player.hud.game_over_timer = 0.0
    assert is_start_menu_visible(state, player)
    assert menu.selected_difficulty == Difficulty.HARD
    _send(state, player, lanes, menu, _key(pygame.K_LEFT), _key(pygame.K_SPACE))
    assert state["phase"] == "PLAYING"
    assert player.lives == player.hud.max_lives
    assert lanes[0].config == GroundLavaConfig.from_dict(config, Difficulty.MID)


def test_menu_is_drawn_only_on_menu_screens(config):
    """main.draw shows the menu at the start, and hides it during play."""
    player, lanes, menu, state = _game(config)
    screen = pygame.display.get_surface()
    point = _button_rect(menu.difficulty_menu, Difficulty.MID)
    point = (point.x + 12, point.centery)
    scene = SceneryAndOverlays(VolcanoBackdrop(screen.get_size(), 360), menu)

    draw_game_frame(screen, state, player, lanes, scene)
    assert (
        tuple(screen.get_at(point))[:3]
        == menu.config.layout.difficulties.highlight_color
    )

    state["phase"] = "PLAYING"
    draw_game_frame(screen, state, player, lanes, scene)
    assert (
        tuple(screen.get_at(point))[:3]
        != menu.config.layout.difficulties.highlight_color
    )


# --- Separate high scores per difficulty -------------------------------------


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_game_over_message_names_the_difficulty(page, difficulty):
    """The React page gets the score and the difficulty it was earned on."""
    WebPageMessenger(page).report_game_over(42, difficulty)
    assert page.posted == [
        {"type": "GAME_OVER", "score": 42, "difficulty": difficulty.value}
    ]


def test_chosen_difficulty_is_remembered_for_the_game(config):
    """Picking a difficulty records it in the game state."""
    player, lanes, menu, state = _game(config)
    _send(state, player, lanes, menu, _key(pygame.K_1))
    assert state[GameStateKey.DIFFICULTY] == Difficulty.EASY


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        (pygame.K_1, Difficulty.EASY),
        (pygame.K_2, Difficulty.MID),
        (pygame.K_3, Difficulty.HARD),
    ],
)
def test_final_score_is_sent_with_its_difficulty(config, page, key, expected):
    """Losing the last life reports the score together with the difficulty played."""
    match = TwoPlayerMatch(WebPageMessenger(page), random.Random(0))
    player, lanes, menu, state = _game(config)
    _send(state, player, lanes, menu, _key(key))

    player.hud.lives = 1
    player.hud.score_tracker.score = 17
    lava = lanes[0].spawn_next_lava()
    lava.x = player.pos.x - lava.rect.width / 2
    lava.rect.x = int(lava.x)
    main.update_game_frame(state, player, lanes, 1280.0, match)

    assert state["phase"] == "GAME_OVER"
    assert page.posted == [
        {"type": "GAME_OVER", "score": 17, "difficulty": expected.value}
    ], "A 1 player game sends no race progress, only its final score"


def test_new_game_opens_on_the_menu_at_mid():
    """A fresh game is running, on the start menu, with MID as the default."""
    state = create_initial_game_state()
    assert state[GameStateKey.RUNNING]
    assert state["phase"] == "START"
    assert state[GameStateKey.DIFFICULTY] == Difficulty.MID


# --- Menu settings come from the injected StartMenuConfig -------------------


@pytest.mark.usefixtures("config")
def test_menu_uses_injected_key_bindings():
    """Custom key bindings replace the defaults."""
    keys = StartMenuKeyBindings(
        previous=(pygame.K_j,), next=(pygame.K_l,), confirm=(pygame.K_x,)
    )
    menu = DifficultyMenu(StartMenuConfig(keys=keys))
    assert menu.handle_event(_key(pygame.K_SPACE)) is None, "Default confirm unbound"
    menu.handle_event(_key(pygame.K_j))
    assert menu.handle_event(_key(pygame.K_x)) == Difficulty.EASY


@pytest.mark.usefixtures("config")
def test_menu_ignores_choose_keys_beyond_the_options():
    """Extra number keys don't pick a difficulty that doesn't exist."""
    keys = StartMenuKeyBindings(choose=(pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4))
    menu = DifficultyMenu(StartMenuConfig(keys=keys))
    assert menu.handle_event(_key(pygame.K_4)) is None
    assert menu.handle_event(_key(pygame.K_3)) == Difficulty.HARD


@pytest.mark.usefixtures("config")
def test_menu_uses_injected_layout():
    """Button size, gap and position come from the layout config."""
    layout = StartMenuLayout(difficulties=ButtonRowStyle((100, 50), 10, 600, 36))
    rects = DifficultyMenu(StartMenuConfig(layout=layout)).buttons.button_rects(1280)
    assert [r.size for r in rects] == [(100, 50)] * 3
    assert rects[1].left - rects[0].right == 10
    assert all(r.centery == 600 for r in rects)


@pytest.mark.usefixtures("config")
def test_menu_can_start_on_another_difficulty():
    """The starting highlight is a constructor choice, not fixed."""
    assert (
        DifficultyMenu(default=Difficulty.HARD).selected_difficulty == Difficulty.HARD
    )


@pytest.mark.usefixtures("config")
@pytest.mark.parametrize("is_mobile", [False, True])
def test_menu_explains_the_controls(is_mobile):
    """Desktop players are told about crouching; phones get the touch guide instead."""
    screen = pygame.display.get_surface()
    menu = DifficultyMenu()
    row = pygame.Rect(0, menu.config.layout.controls_y - 15, 1280, 30)
    touch_hint = "Drag on the left to move" if is_mobile else None

    screen.fill((0, 0, 0))
    menu.draw(screen, is_mobile=is_mobile, controls_hint=touch_hint)
    drawn = pygame.mask.from_threshold(
        screen.subsurface(row), (255, 255, 255), (1, 1, 1, 255)
    ).count()
    assert drawn > 0
    assert "crouch" in menu.config.text.desktop_controls


@pytest.mark.usefixtures("config")
def test_mobile_menu_without_a_touch_hint_skips_the_controls_line():
    """Crouch controls are never shown on a phone."""
    screen = pygame.display.get_surface()
    menu = DifficultyMenu()
    row = pygame.Rect(0, menu.config.layout.controls_y - 15, 1280, 30)
    screen.fill((0, 0, 0))
    menu.draw(screen, is_mobile=True)
    assert (
        pygame.mask.from_threshold(
            screen.subsurface(row), (255, 255, 255), (1, 1, 1, 255)
        ).count()
        == 0
    )
