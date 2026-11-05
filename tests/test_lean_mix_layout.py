"""mix stays split: every old name imports from the package, and the imports point one way (DJAI-122, 127)."""
import ast
from pathlib import Path

import djai.lean
import djai.lean.mix as mix

LEAN = Path(djai.lean.__file__).parent


def _imports(path: Path) -> set[str]:
    """Internal modules a file imports, at any depth, as paths from djai.lean."""
    pkg = path.parent.relative_to(LEAN).parts
    out = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.ImportFrom) and n.level:
            base = pkg[:len(pkg) - n.level + 1]
            mods = [n.module] if n.module else [a.name for a in n.names]
            out |= {".".join((*base, m)) for m in mods}
    return out


def test_every_name_of_the_facade_exists():
    assert {"Deck", "plan", "render", "add_outro", "_place_riser", "_lufs"} <= set(mix.__all__)
    assert [n for n in mix.__all__ if not hasattr(mix, n)] == []


def test_the_engine_does_not_import_the_critics():
    for path in [*(LEAN / "mix").glob("*.py"), *(LEAN / f"{m}.py" for m in ("chooser", "bridge", "transition_fx", "fills", "fx", "loudness"))]:
        assert not [m for m in _imports(path) if m.split(".")[0] == "ears"], path.name


def test_sound_modules_do_not_import_the_mixer_back():
    assert not [m for m in _imports(LEAN / "transition_fx.py") if m.split(".")[0] == "mix"]
    assert not [m for m in _imports(LEAN / "loudness.py")]
    assert {m for m in _imports(LEAN / "bridge.py") if m.split(".")[0] == "mix"} == {"mix.deck"}
