"""No style setting is silently ignored (DJAI-683): what a style file holds is read by something, and the rest is refused."""
import ast
import copy
import re
import tomllib
from pathlib import Path

import pytest

from djai.lean.producer import styles

HERE = Path(styles.__file__).parent
CHECKS = {"problems", "_unread", "_tempo", "_drums", "_clips", "_arrangements", "_mix", "_when_problems", "_variant_tables",
          "_rules", "_forms", "_bus_tables"}                      # reading a key to check it is not reading it


def _readers() -> str:
    """The source of everything that may read a style, without the checks and the list of what a style may hold."""
    tree = ast.parse((HERE / "styles.py").read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name in CHECKS)
                 and not (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("HOLDS", "OVERRIDES", "_ASKED", "_PATTERN_CLIP"))]
    others = [p.read_text(encoding="utf-8") for p in sorted(HERE.glob("*.py")) if not p.name.startswith(("sounds_", "devices", "styles"))]
    return "\n".join([ast.unparse(tree), *others])


def _read_somewhere(key: str, source: str) -> bool:
    return bool(re.search(rf"""["']{key}["']|\.{key}\b""", source))


def test_every_key_a_style_may_hold_is_read_by_something():
    source = _readers()
    unread = [(table, key) for table, keys in styles.HOLDS.items() for key in keys
              if not _read_somewhere(key, source) and key not in styles.BUS_TABLES]      # the bus tables are read by name
    assert unread == []
    assert not _read_somewhere("sparkle", source)                   # the search can say no
    assert set(styles.BUS_TABLES) <= set(styles.HOLDS["a style"]) and "BUS_TABLES.items()" in source


@pytest.mark.parametrize("name", styles.names())
def test_every_style_file_holds_only_what_is_read_and_anything_else_is_refused_by_its_name(name):
    data = tomllib.loads((styles.FOLDER / f"{name}.toml").read_text(encoding="utf-8"))
    assert styles.problems(data) == []
    places = {"": lambda d: d, "tempo.": lambda d: d["tempo"], "swing.": lambda d: d["swing"], "fits.": lambda d: d["fits"],
              "drums.": lambda d: d["drums"][0], "bass.": lambda d: d["bass"], "bass.patterns.": lambda d: d["bass"]["patterns"][0],
              "chords.": lambda d: d["chords"], "chords.patterns.": lambda d: d["chords"]["patterns"][0], "hook.": lambda d: d["hook"],
              "arrangements.": lambda d: d["arrangements"][0], "arrangements.sections.": lambda d: d["arrangements"][0]["sections"][0],
              "transitions.": lambda d: d["transitions"][0], "master.": lambda d: d["master"],
              f"duck.{next(iter(data['duck']), 'bass')}.": lambda d: d["duck"][next(iter(data["duck"]))]}
    for where, table in places.items():
        spoiled = copy.deepcopy(data)
        table(spoiled)["sparkle"] = 1
        assert any(w.startswith(f"{where}sparkle: nothing reads it") for w in styles.problems(spoiled)), where


def test_what_the_choice_of_a_style_adds_to_fits_is_read_too():
    extra = tomllib.loads(styles.SUITS.read_text(encoding="utf-8"))
    assert extra and all(set(table) <= set(styles.HOLDS["fits"]) for table in extra.values())
