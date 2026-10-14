"""Explicit software fixture admission; never called by the product loader."""
import hashlib
import json
import os
from pathlib import Path
import stat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CURRENT_FIXTURE_ROOT = None


def owned_under_pytest(path, *, private=False):
    if CURRENT_FIXTURE_ROOT is None:
        raise ValueError("Actual pytest temporary root was not independently captured.")
    root, original = CURRENT_FIXTURE_ROOT
    current = root.lstat()
    if (current.st_dev, current.st_ino, current.st_mode) != original:
        raise ValueError("Actual pytest temporary root identity changed.")
    location = Path(path).absolute()
    relative = location.relative_to(root)
    if '..' in relative.parts:
        raise ValueError('Fixture path contains parent traversal.')
    if private and not relative.parts:
        raise ValueError("Private fixture directory cannot be the pytest root itself.")
    for folder in [root, *[root.joinpath(*relative.parts[:i]) for i in range(1, len(relative.parts)+1)]]:
        row = folder.lstat()
        if not stat.S_ISDIR(row.st_mode) or folder.is_symlink() or getattr(row, "st_file_attributes", 0) & 1024:
            raise ValueError("Fixture path contains a non-directory or linked ancestor.")
    return location


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def verify_origin():
    origin = json.loads((HERE / 'CURRENT-SOURCE-ORIGIN.json').read_bytes())
    if origin.get('status') != 'fresh_integrated_source_admitted_software128_not_executed':
        raise ValueError('This successor awaits actual reviewed core integration and fresh source capture.')
    for name, row in origin['files'].items():
        if identity(ROOT / name) != row:
            raise ValueError('Explicit current fixture source epoch changed: ' + name)
    names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    if names != origin['production_members']:
        raise ValueError('Current production source membership changed.')
    tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    if tests != origin['permanent_test_members']:
        raise ValueError('Current permanent-test source membership changed.')
    return origin


def prepare_current_fixture(tmp_path, monkeypatch, namespace):
    """Bind the actual private HERE manifest before the genuine driver imports.

    Tests already using private mutation-safe copies keep that same directory.
    Direct legacy fixtures get a new owned copy. Only a known original manifest
    may be replaced in a test-owned directory; no repository authority is edited.
    """
    operation_root = owned_under_pytest(tmp_path)
    monkeypatch.setitem(namespace, 'CURRENT_FIXTURE_ROOT', CURRENT_FIXTURE_ROOT[0])
    family = namespace['CURRENT_FIXTURE_FAMILY']
    current = (HERE / (family + '-CURRENT-SOURCE-PINS.json')).read_bytes()
    historical = (HERE / 'originals' / (family + '-SOURCE-PINS.json')).read_bytes()
    data = json.loads(current)
    for name, row in data['files'].items():
        if identity(ROOT / name) != row:
            raise ValueError('Current fixture authority changed: ' + name)
    original = ROOT / 'development' / ('jam-alt-' + family + '-candidate')
    location = Path(namespace['HERE']).resolve()
    if location == original.resolve():
        private = operation_root / ('current-admitted-' + family)
        private.mkdir()
        names = ['driver_candidate.py', 'scorer_candidate.py', 'FIXED-PROTOCOL.json']
        if family == 'publisher-reference':
            names.append('publisher_reference.py')
        for name in names:
            raw = (original / name).read_bytes()
            with (private / name).open('xb') as stream:
                stream.write(raw)
            if (private / name).read_bytes() != raw:
                raise ValueError('Fixture copy bytes differ: ' + name)
        with (private / 'SOURCE-PINS.json').open('xb') as stream:
            stream.write(current)
        monkeypatch.setitem(namespace, 'HERE', private)
    else:
        # Parser/terminal/grant fixtures have already made these private copies.
        # Their mutation targets must stay associated with the real driver HERE.
        location = owned_under_pytest(namespace['HERE'], private=True)
        target = location / 'SOURCE-PINS.json'
        before = target.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or target.is_symlink():
            raise ValueError('Private fixture manifest is not a regular owned leaf.')
        if target.read_bytes() not in (historical, current):
            raise ValueError('Private fixture manifest differs from both declared epochs.')
        with target.open('r+b') as stream:
            descriptor = os.fstat(stream.fileno())
            if (before.st_dev, before.st_ino) != (descriptor.st_dev, descriptor.st_ino):
                raise ValueError('Private fixture manifest ownership changed.')
            stream.seek(0); stream.write(current); stream.truncate()
        if target.read_bytes() != current:
            raise ValueError('Current private manifest failed byte readback.')
