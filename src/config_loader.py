"""Module to load configuration settings from a JSON file."""

import json
from pathlib import Path


def load_config(filepath=None) -> dict:
    """Load configuration data from the JSON file in the parent directory."""
    if filepath is None:
        current_dir = Path(__file__).resolve().parent
        filepath = current_dir.parent / "config.json"
    else:
        filepath = Path(filepath)

    if not filepath.exists():
        raise FileNotFoundError(f"Configuration file not found at: {filepath}")
    
    with open(filepath, "r") as f:
        return json.load(f)
