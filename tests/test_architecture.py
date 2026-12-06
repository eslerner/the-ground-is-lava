"""Guard the project's architecture: no global or class-level shared values.

Settings live in config dataclasses (config/configs.py) passed into the classes that
use them; named constants live in enums (config/data_structs.py). This test fails if
a module-level variable or a class-level constant creeps back in.
"""

import ast
from pathlib import Path

import pytest


def _source_files() -> list[Path]:
    src = Path(__file__).resolve().parent.parent / "src"
    return sorted(path for path in src.rglob("*.py") if "build" not in path.parts)


def _is_enum(cls: ast.ClassDef) -> bool:
    return any(ast.unparse(base).endswith("Enum") for base in cls.bases)


def _is_dataclass(cls: ast.ClassDef) -> bool:
    return any("dataclass" in ast.unparse(d) for d in cls.decorator_list)


def _globals_in(path: Path) -> list[str]:
    """Module-level assignments, plus class-level ones outside enums/dataclasses."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            found.append(f"{path.name}:{node.lineno} module-level {ast.unparse(node)}")
        if isinstance(node, ast.ClassDef) and not _is_enum(node):
            for member in node.body:
                is_field = isinstance(member, ast.AnnAssign) and _is_dataclass(node)
                if isinstance(member, (ast.Assign, ast.AnnAssign)) and not is_field:
                    found.append(
                        f"{path.name}:{member.lineno} {node.name} class-level "
                        f"{ast.unparse(member)}"
                    )
    return found


def test_source_files_are_found():
    """The scan below actually looks at the game's modules."""
    names = {path.name for path in _source_files()}
    assert {"main.py", "difficulty_menu.py", "hud.py", "lava.py"} <= names


@pytest.mark.parametrize(
    "path", _source_files(), ids=lambda path: f"{path.parent.name}/{path.name}"
)
def test_no_global_or_class_level_variables(path):
    """Use a config dataclass (config/configs.py) or an enum (config/data_structs.py)."""
    found = _globals_in(path)
    assert not found, "; ".join(found)


def test_scan_catches_globals(tmp_path):
    """Sanity check: the scan flags module and class-level values."""
    sample = tmp_path / "sample.py"
    sample.write_text(
        "LIMIT = 3\n"
        "class Menu:\n"
        "    TITLE = 'x'\n"
        "    def __init__(self):\n"
        "        self.title = 'ok'\n",
        encoding="utf-8",
    )
    found = _globals_in(sample)
    assert len(found) == 2
    assert "LIMIT" in found[0] and "TITLE" in found[1]
