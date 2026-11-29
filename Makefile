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

install:
	python3 -m pip install -r requirements.txt

web:
	python3 -m pygbag --build ./src