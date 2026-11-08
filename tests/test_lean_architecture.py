"""Layering: the engine is self-contained, and the optional tagger refuses what it cannot vouch for."""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

from djai.lean import filehash, tagger

LEAN = Path(__file__).resolve().parents[1] / "src" / "djai" / "lean"
VENDORED = "bs_roformer"          # upstream model code kept as published
OUTSIDE_OK = {("djai", "__version__")}      # manifest.py records the package version


def _absolute(path: Path, node: ast.ImportFrom) -> str:
    """The dotted module an ``import from`` names, with relative levels resolved against ``path``."""
    if not node.level:
        return node.module or ""
    package = ["djai", "lean", *path.relative_to(LEAN).parent.parts]
    base = package[:len(package) - (node.level - 1)]
    return ".".join([*base, *([node.module] if node.module else [])])


def _outside_imports():
    for path in sorted(LEAN.rglob("*.py")):
        if VENDORED in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [(a.name, None) for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                module = _absolute(path, node)
                names = [(module, a.name) for a in node.names]
            else:
                continue
            for module, name in names:
                top = module.split(".")
                if top[0] != "djai" or top[:2] == ["djai", "lean"] or (module, name) in OUTSIDE_OK:
                    continue
                yield f"{path.relative_to(LEAN)}:{node.lineno} imports {module}{'.' + name if name else ''}"


def test_the_engine_imports_nothing_from_outside_lean():
    assert list(_outside_imports()) == []


def test_the_pre_lean_modules_are_gone():
    left = sorted(p.name for p in LEAN.parent.glob("*.py") if p.name != "__init__.py")
    assert left == []


def test_sha256_file_matches_hashlib(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"x" * (filehash.BLOCK + 17))
    assert filehash.sha256_file(f) == hashlib.sha256(f.read_bytes()).hexdigest()


def test_tagger_without_a_model_directory_is_missing_not_broken(tmp_path):
    assert tagger.installed_manifest(tmp_path) is None
    with pytest.raises(ValueError, match="missing"):
        tagger.Cnn14Inference(tmp_path)


def test_tagger_refuses_a_manifest_for_another_checkpoint(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps({"checkpoint_publisher_md5": "0" * 32, "classes": 527}))
    with pytest.raises(ValueError, match="Invalid Cnn14 manifest"):
        tagger.installed_manifest(tmp_path)


def test_tagger_refuses_assets_that_do_not_match_the_manifest(tmp_path):
    assets = {name: {"bytes": 1, "sha256": "0" * 64} for name in tagger.ASSETS}
    (tmp_path / "manifest.json").write_text(json.dumps(
        {"checkpoint_publisher_md5": tagger.CHECKPOINT_MD5, "classes": 527, "assets": assets}))
    for name in tagger.ASSETS:
        (tmp_path / name).write_bytes(b"ab")
    with pytest.raises(ValueError, match="integrity"):
        tagger.installed_manifest(tmp_path)


def test_tagger_refuses_a_checkpoint_with_the_wrong_layers():
    class Shaped:
        def __init__(self, *shape):
            self.shape = shape
    with pytest.raises(ValueError, match="layout mismatch"):
        tagger.validate_state({"fc1.weight": Shaped(1, 1)})


def _stray_prints():
    """``print`` calls outside a command line's ``main`` (or ``__main__`` block): library code logs instead."""
    for path in sorted(LEAN.rglob("*.py")):
        if VENDORED in path.parts:
            continue

        def walk(node, allowed):
            for child in ast.iter_child_nodes(node):
                ok = allowed
                if isinstance(child, ast.FunctionDef) and child.name in ("main", "emit"):
                    ok = True       # emit: the log handler that writes where print would
                if (isinstance(child, ast.If) and isinstance(child.test, ast.Compare)
                        and getattr(child.test.left, "id", None) == "__name__"):
                    ok = True
                if isinstance(child, ast.Call) and getattr(child.func, "id", None) == "print" and not allowed:
                    yield f"{path.relative_to(LEAN)}:{child.lineno}"
                yield from walk(child, ok)

        yield from walk(ast.parse(path.read_text(encoding="utf-8")), False)


def test_library_code_logs_instead_of_printing():
    assert list(_stray_prints()) == []
