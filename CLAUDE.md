# The Ground Is Lava

A pygame arcade game (desktop, and in the browser via pygbag) where the player
dodges lava characters: jump over ground lava, crouch under flying lava. A web
page in `web/` hosts the browser build and runs two-player races.

## Layout

- `src/` — the game. `main.py` runs the loop; `config/` holds settings
  (`config.json`, config dataclasses in `configs.py`, enums in
  `data_structs.py`); `controls/`, `entities/`, `network/`, `ui/`.
- `src/assets/images/` — sprites. Lava art is `lava_<art>_<1..8>.png`, one
  set per `LavaArt` enum value.
- `tests/` — mirrors `src/`: a test for `src/<pkg>/<module>.py` lives in
  `tests/<pkg>/test_<module>.py`. Cross-cutting tests (`test_architecture.py`,
  `test_main.py`), shared fixtures (`conftest.py`) and input helpers
  (`events.py`) stay at the top level.

## Commands

- `make quality` — ruff, black, isort, pylint. **It must always pass**, with
  no new warnings, before work is done. Fix the code; don't silence a check
  unless the code is right and the check is wrong, and then only inline with
  the narrowest `# pylint: disable=<check>`.
- Tests: `uv run --with pytest pytest` (pytest isn't a project dependency yet,
  so plain `make test` / `uv run pytest` can't find it).
- `make run` — play the game on desktop.

## Coding rules

- **No global or class-level variables.** Settings go in config dataclasses
  (`config/configs.py`) passed into the classes that use them; named
  constants go in enums (`config/data_structs.py`). `tests/test_architecture.py`
  enforces this.
- **Explicit names.** Every class, method and function name says what it is or
  does, so a new developer understands it without reading comments or the
  body: `MobileTouchPointer`, not `Pointer`; `count_down_and_check_spawn_due`,
  not `tick`; `lose_life_and_respawn`, not `take_hit`. Booleans read as
  questions (`is_`, `has_`, `can_`). Plain `update` / `draw` / `handle_event`
  are fine for game-loop objects.
- **SOLID.** One responsibility per class (split a class when pylint reports
  too many attributes, locals or branches, rather than disabling the check).
  Code to shared interfaces: every lava lane subclasses `LavaHazardLane`, so
  the game loop treats them alike. Inject dependencies (configs, RNGs,
  transports) rather than creating them inside, so tests can swap them.
- **DRY.** Before writing logic, look for an existing helper (e.g.
  `AnimationFrameTimer`, `LavaCharacterSpawner`, `asset_images_directory`,
  `crop_frames_to_shared_bounds`). When the same steps appear twice, extract
  them.
- **Remove what's unused.** Code that only tests call isn't part of the game;
  delete it and have the test check the behaviour directly.
- **Keep the wire formats.** JSON keys sent to the web page, `config.json`
  keys and enum values are contracts with `web/` and saved settings; rename
  Python identifiers freely, but not those strings.

## Testing rules

- **Add unit tests for all new functionality** wherever it's possible, in the
  test file that mirrors the module.
- **Tests must never be flaky.** Seed every RNG (`random.Random(seed)`), never
  depend on wall-clock time or real sleeps, drive time with explicit `dt`
  values, and pick binary-exact floats (0.25, 0.125, ...) when asserting
  exact sums. A test that passes once must pass every run.
- Run the suite more than once when tests touch timing or randomness.
- pygame runs headless in tests (`SDL_VIDEODRIVER=dummy`, set in
  `conftest.py`).
