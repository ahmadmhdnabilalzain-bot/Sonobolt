"""Actual default import and prepared descriptor, no analysis/model/media use.

Only original fixture byte anchors are synthetic. Selected upstream parser,
runner and scorer modules are exact actual20-GREEN physical source copies, and
are loaded by the candidate's genuine default loader. No fake _driver facade.
"""
import importlib.util
import json
from pathlib import Path
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGINAL = ROOT / 'development/jam-alt-authentic-launcher-candidate'
UPSTREAM = ROOT / 'development/jam-alt-publisher-reference-candidate'
PREFIX = 'development/jam-alt-publisher-reference-candidate/'
FILES = ('driver_candidate.py', 'publisher_reference.py', 'scorer_candidate.py')
STATUS = 'earned_actual_publisher20_green'


def _load(path, label):
    spec = importlib.util.spec_from_file_location(label + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _case(tmp_path, monkeypatch, *, status=STATUS):
    fixture = _load(ORIGINAL / 'fixture.py', '_default_original_fixture_')
    monkeypatch.setattr(fixture, 'HERE', HERE)
    api, root, fixed, sources, metadata, code = fixture.case(tmp_path, monkeypatch)
    pins = json.loads((HERE / 'UPSTREAM20-PINS.json').read_bytes())['files']
    files = {}
    for name in FILES:
        path = root / PREFIX / name
        fixture.save(path, (UPSTREAM / name).read_bytes())
        row = fixture.identity(path)
        assert {k: row[k] for k in ('bytes', 'sha256')} == pins[name]
        files[PREFIX + name] = pins[name]
    codes = {'status': 'tiny byte geometry plus exact genuine publisher20 code',
             'publisher_reference_status': status, 'files': files}
    fixture.save(api.CODE_PINS_PATH, json.dumps(codes, sort_keys=True).encode())
    row = fixture.identity(api.CODE_PINS_PATH)
    monkeypatch.setattr(api, 'CODE_PINS_PIN', (row['bytes'], row['sha256']))
    return api, root, fixed, metadata, fixture, codes


def _default(api, root):
    token = api._DRIVER_ROOT.set(root)
    try:
        return api._driver()
    finally:
        api._DRIVER_ROOT.reset(token)


def test_candidate_default_inventory_refreshes_only_three_genuine_publisher20_sources():
    original = json.loads((ORIGINAL / 'CODE-PINS.json').read_bytes())
    candidate = json.loads((HERE / 'CODE-PINS.json').read_bytes())
    pins = json.loads((HERE / 'UPSTREAM20-PINS.json').read_bytes())['files']
    assert set(candidate['files']) == set(original['files'])
    for name in FILES:
        assert candidate['files'][PREFIX + name] == pins[name]
    for path, value in original['files'].items():
        if path not in {PREFIX + name for name in FILES}:
            assert candidate['files'][path] == value
    assert candidate['publisher_reference_status'] == STATUS


def test_admission_binds_exact_existing_prepared_clock_without_opening_raw_reference(tmp_path, monkeypatch):
    api, root, fixed, metadata, fixture, _ = _case(tmp_path, monkeypatch)
    raw = metadata[api.RAW_METADATA_RELATIVE]
    original_open = Path.open
    def unopened(path, *args, **kwargs):
        assert path != raw, 'Default descriptor must remain reference-blind before predictions.'
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', unopened)
    admitted = api.admit_fixed_pair(root)
    expected = fixture.identity(metadata['benchmarks/jam-alt-pilot/prepared.json'])
    assert admitted['protocol']['reference']['clock_metadata_reference'] == expected
    assert admitted['raw_reference']['hash_verified'] is False
    assert str(raw) not in admitted['authorities']
    assert admitted['authorities'][expected['path']]['sha256'] == expected['sha256']
    assert admitted['protocol']['reference']['metadata_reference']['sha256'] == fixed['retained_metadata'][api.RAW_METADATA_RELATIVE]['sha256']


def test_real_default_loader_imports_actual20_driver_parser_and_scorer_without_numeric_execution(tmp_path, monkeypatch):
    api, root, _, _, fixture, codes = _case(tmp_path, monkeypatch)
    admitted = api.admit_fixed_pair(root)
    driver = _default(api, root)
    assert Path(driver.__file__) == root / PREFIX / 'driver_candidate.py'
    assert callable(driver.run_pair)
    parser = driver._publisher_reference()
    scorer = driver._scorer()
    assert Path(parser.__file__) == root / PREFIX / 'publisher_reference.py'
    assert Path(scorer.__file__) == root / PREFIX / 'scorer_candidate.py'
    assert callable(parser.admit_reference)
    # Check actual origin/full byte identities after all genuine import callbacks.
    for name in FILES:
        row = fixture.identity(root / PREFIX / name)
        assert {k: row[k] for k in ('bytes', 'sha256')} == codes['files'][PREFIX + name]
    assert admitted['protocol']['reference']['clock_metadata_reference']['path'] == str(root / 'benchmarks/jam-alt-pilot/prepared.json')


@pytest.mark.parametrize('status', [
    'earned_actual_publisher10_green',
    'pending_actual_publisher10_green_no_authentic_activation',
    'unknown',
])
def test_old_pending_or_unknown_source_epoch_cannot_enter_default_loader(tmp_path, monkeypatch, status):
    api, root, _, _, _, _ = _case(tmp_path, monkeypatch, status=status)
    with pytest.raises(ValueError):
        _default(api, root)


@pytest.mark.parametrize('name', FILES)
def test_wrong_upstream_bytes_are_rejected_before_default_module_return(tmp_path, monkeypatch, name):
    api, root, _, _, _, _ = _case(tmp_path, monkeypatch)
    path = root / PREFIX / name
    with path.open('ab') as stream:
        stream.write(b'\n# changed after original declaration\n')
    with pytest.raises(ValueError):
        _default(api, root)


def test_existing_prepared_clock_identity_cannot_be_rebased_to_changed_bytes(tmp_path, monkeypatch):
    api, root, _, metadata, _, _ = _case(tmp_path, monkeypatch)
    path = metadata['benchmarks/jam-alt-pilot/prepared.json']
    with path.open('ab') as stream:
        stream.write(b'changed')
    with pytest.raises(ValueError):
        api.admit_fixed_pair(root)
