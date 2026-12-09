.PHONY: run quality test install

run:
	uv run python ./src/main.py

activate:
	./.venv/Scripts/activate

quality:
	uv run ruff check --fix
	uv run black .
	uv run isort .
	uv run pylint .

test:
	uv run --with pytest pytest
	npm --prefix web test

install:
	uv pip install -r requirements.txt

# --ume_block 0: start straight after the loading bar, with no "click/touch
# page" prompt. That prompt only exists to unlock browser audio; the game has none.
web-build:
	uv run python -c "import shutil; shutil.rmtree('src/build', ignore_errors=True)"
	uv run python -m pygbag --ume_block 0 --build ./src
	uv run python -c "import shutil; shutil.rmtree('web/public/game-build', ignore_errors=True)"
	uv run python -c "import shutil; shutil.move('src/build/web', 'web/public/game-build')"

web-run:
	npm --prefix web run dev
