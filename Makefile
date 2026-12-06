.PHONY: run quality test install

run:
	python3 ./src/main.py

activate:
	./.venv/Scripts/activate

quality:
	python3 -m uv run ruff check --fix
	python3 -m uv run black .
	python3 -m uv run isort .
	python3 -m uv run pylint .

test:
	python3 -m uv run pytest
	npm --prefix web test

install:
	python3 -m pip install -r requirements.txt

# --ume_block 0: start straight after the loading bar, with no "click/touch
# page" prompt. That prompt only exists to unlock browser audio; the game has none.
web-build:
	python3 -c "import shutil; shutil.rmtree('src/build', ignore_errors=True)"
	python3 -m pygbag --ume_block 0 --build ./src
	python3 -c "import shutil; shutil.rmtree('web/public/game-build', ignore_errors=True)"
	python3 -c "import shutil; shutil.move('src/build/web', 'web/public/game-build')"

web-run:
	npm --prefix web run dev
