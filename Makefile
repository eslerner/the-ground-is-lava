.PHONY: run

run:
	python3 ./src/main.py

activate:
	./.venv/Scripts/activate

quality:
	python3 -m uv run ruff check
	python3 -m uv run ruff format
