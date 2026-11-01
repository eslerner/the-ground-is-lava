.PHONY: run quality test install

run:
	python3 ./src/main.py

activate:
	./.venv/Scripts/activate

quality:
	python3 -m uv run ruff check
	python3 -m uv run ruff format

test:
	python3 -m uv run pytest

install:
	python3 -m pip install -r requirements.txt
