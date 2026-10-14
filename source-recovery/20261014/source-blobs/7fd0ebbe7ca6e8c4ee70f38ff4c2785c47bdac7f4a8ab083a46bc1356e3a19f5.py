"""Original source epoch before private imports; no canonical module override."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import types

import pytest


ROOT = Path(__file__).resolve().parents[3]
CANDIDATE = Path(__file__).resolve().parents[1]


def _stamp(path):
    s = path.lstat()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def _parents(path):
    rows = []
    for parent in reversed(path.parents):
        s = parent.lstat()
        assert parent.resolve() == parent and not parent.is_symlink() and stat.S_ISDIR(s.st_mode)
        rows.append((str(parent), s.st_dev, s.st_ino, s.st_mode))
    return tuple(rows)


def _hold(path):
    before = _stamp(path)
    parents = _parents(path)
    assert path.is_file() and not path.is_symlink() and path.resolve() == path
    assert stat.S_ISREG(before[2]) and before[3] == 1 and 0 <= before[4] <= 16*1024**2
    with path.open("rb") as stream:
        descriptor = os.fstat(stream.fileno())
        assert (descriptor.st_dev, descriptor.st_ino, descriptor.st_mode, descriptor.st_nlink,
                descriptor.st_size, descriptor.st_mtime_ns) == before[:-1]
        raw = stream.read(before[4]+1)
        descriptor = os.fstat(stream.fileno())
        assert (descriptor.st_dev, descriptor.st_ino, descriptor.st_mode, descriptor.st_nlink,
                descriptor.st_size, descriptor.st_mtime_ns) == before[:-1]
    assert _stamp(path) == before and len(raw) == before[4] and _parents(path) == parents
    return path, before, raw, parents


def _matches(row, path, raw):
    return (row["path"] == path.relative_to(ROOT).as_posix()
            and row["bytes"] == len(raw) and row["sha256"] == hashlib.sha256(raw).hexdigest())


def _members():
    return {"production_epochs": sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/"src/djai").rglob("*.py")),
            "permanent_test_epochs": sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/"tests").rglob("*.py"))}


@pytest.fixture(scope="module")
def subjects():
    association_path = CANDIDATE / "CURRENT-SOURCE-ASSOCIATION.json"
    association_held = _hold(association_path)
    association = json.loads(association_held[2])
    assert association["schema"] == "queue-current-pyin-canonical-admission-v1"
    mode = os.environ.get("DJAI_PYIN_CANONICAL")
    assert mode in (None, "1"), "No implicit fallback between control modes"
    canonical = mode == "1"
    historical_path = CANDIDATE / "SOURCE-ORIGIN.json"
    historical_held = _hold(historical_path)
    assert _matches(association["historical_private_origin"], historical_path, historical_held[2])
    historical = json.loads(historical_held[2])
    setup_names = {"development/pyin-production-integration-candidate/tests/conftest.py",
                   "development/pyin-production-integration-candidate/tests/test_pyin_implementation_closure.py"}
    assert set(association["setup_files"]) == setup_names
    if canonical:
        origin = association
        assert len(origin["production_epochs"]["integrated"]["members"]) == 128
        assert len(origin["permanent_test_epochs"]["integrated"]["members"]) == 127
    else:
        # Only setup authority changes; whole historical private epochs stay literal.
        origin = {**historical, "files": {**historical["files"], **association["setup_files"]}}
    held = [association_held, historical_held]
    files = origin["files"]
    assert isinstance(files, dict)
    for name, row in files.items():
        assert row["path"] == name
        captured = _hold(ROOT/name)
        assert _matches(row, captured[0], captured[2])
        held.append(captured)
    members = _members()
    current = {name: _hold(ROOT/name) for names in members.values() for name in names}
    matches = []
    for epoch_name in ("baseline", "integrated"):
        compatible = True
        for kind, names in members.items():
            assert set(origin[kind]) == {"baseline", "integrated"}
            epoch = origin[kind][epoch_name]
            assert sorted(epoch["members"]) == sorted(epoch["files"])
            compatible = compatible and sorted(epoch["members"]) == names
            if compatible:
                compatible = all(_matches(epoch["files"][name], current[name][0], current[name][2]) for name in names)
        if compatible:
            matches.append(epoch_name)
    # Select a whole production+test epoch; identical permanent-test sets do
    # not make an otherwise different production epoch interchangeable.
    assert len(matches) == 1, "Exactly one complete source/test epoch must match"
    selected_epoch = matches[0]
    held.extend(current.values())
    private_members = {"source": sorted((CANDIDATE/"src/djai").glob("*.py")),
                       "test": sorted((CANDIDATE/"tests").glob("*.py"))}
    required = private_members["source"] + private_members["test"]
    assert all(p.relative_to(ROOT).as_posix() in files for p in required)
    name = "djai" if canonical else "_pyin_production_connection_controls"
    if canonical:
        assert selected_epoch == "integrated"
        for path in (CANDIDATE/"src/djai").glob("*.py"):
            canonical_path = ROOT/"src/djai"/path.name
            relative = canonical_path.relative_to(ROOT).as_posix()
            assert _matches(origin["production_epochs"][selected_epoch]["files"][relative],
                            canonical_path, current[relative][2])
    else:
        assert name not in sys.modules
        package = types.ModuleType(name)
        package.__path__ = [str(CANDIDATE/"src/djai"), str(ROOT/"src/djai")]
        sys.modules[name] = package
    try:
        modules = {key: importlib.import_module(name+"."+module) for key, module in
                   (("exact", "pyin_exact"), ("frontend", "pyin_frontend"),
                    ("tracking", "pitch_tracking"), ("worker", "pitch_worker"))}
        for module in modules.values():
            expected_root = ROOT/"src/djai" if canonical else CANDIDATE/"src/djai"
            assert Path(module.__file__).resolve() == expected_root/(module.__name__.split('.')[-1]+'.py')
        for module_name, (size, digest) in modules["exact"].SOURCE_PINS.items():
            installed = modules["exact"].pinned_module(module_name)
            path = Path(installed.__file__).resolve()
            captured = _hold(path)
            raw = captured[2]
            assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
            held.append(captured)
        yield types.SimpleNamespace(**modules, package_name=name, root=ROOT, candidate=CANDIDATE,
                                    canonical_mode=canonical, selected_epoch=selected_epoch)
    finally:
        for path, stamp, raw, parents in held:
            assert _hold(path) == (path, stamp, raw, parents)
        assert _members() == members
        assert sorted((CANDIDATE/"src/djai").glob("*.py")) == private_members["source"]
        assert sorted((CANDIDATE/"tests").glob("*.py")) == private_members["test"]
        if not canonical:
            for key in list(sys.modules):
                if key == name or key.startswith(name+"."):
                    del sys.modules[key]
