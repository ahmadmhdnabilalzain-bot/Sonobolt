"""Actual default import and prepared descriptor, no analysis/model/media use.

Only original fixture byte anchors are synthetic. Selected upstream parser,
runner and scorer modules are exact current-word17 driver and unchanged parser/scorer physical source copies, and
are loaded by the candidate's genuine default loader. No fake _driver facade.
"""
import importlib.util
from copy import deepcopy
import json
import hashlib
import stat
from pathlib import Path
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LAUNCH = ROOT / 'development/jamalt-current-word-natural-launch-candidate'
UPSTREAM = ROOT / 'development/jamalt-current-word-summary-owner-successor'
PREFIX = 'development/jamalt-current-word-summary-owner-successor/'
FILES = ('driver_candidate.py', 'publisher_reference.py', 'scorer_candidate.py')
STATUS = 'qualified_actual_current_word17_source'
QUALIFICATION = ROOT / '.runtime/jamalt-valid-fade17-actual/QUALIFIED.json'


def physical(path):
    rows = []
    for parent in reversed(path.parents):
        s = parent.lstat()
        assert stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode)
        assert not getattr(s, 'st_file_attributes', 0) & 0x400
        rows.append((str(parent), s.st_dev, s.st_ino, s.st_mode))
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    assert not getattr(s, 'st_file_attributes', 0) & 0x400
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns, tuple(rows))

@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    path = HERE / 'SOURCE-PINS.json'
    before = physical(path); raw = path.read_bytes()
    assert physical(path) == before
    origin = json.loads(raw)
    def membership():
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')) == origin['production_source_members']
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')) == origin['permanent_test_members']
        assert len(origin['production_source_members']) == 114
        assert len(origin['permanent_test_members']) == 125
    membership()
    retained = []
    for name, row in origin['files'].items():
        target = ROOT / name
        assert target.resolve() == target and row['path'] == name
        prior = physical(target); buffer = target.read_bytes()
        assert (len(buffer), hashlib.sha256(buffer).hexdigest()) == (row['bytes'], row['sha256'])
        assert physical(target) == prior
        retained.append((target, prior, buffer))
    required = {'development/jamalt-current-word-controls-candidate/harness.py',
        'development/jamalt-current-word-controls-candidate/test_connected_word.py',
        'development/jamalt-current-word-connection-candidate/driver_candidate.py'}
    assert required <= set(origin['files'])
    assert set(origin['production_source_members']+origin['permanent_test_members']) <= set(origin['files'])
    yield
    membership()
    for target, prior, buffer in retained:
        assert physical(target) == prior and target.read_bytes() == buffer
        assert physical(target) == prior
    assert physical(path) == before and path.read_bytes() == raw
    assert physical(path) == before


def _load(path, label):
    spec = importlib.util.spec_from_file_location(label + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _case(tmp_path, monkeypatch, *, status=STATUS):
    fixture = _load(HERE / 'original_fixture.py', '_default_original_fixture_')
    monkeypatch.setattr(fixture, 'HERE', LAUNCH)
    api, root, fixed, sources, metadata, code = fixture.case(tmp_path, monkeypatch)
    declared = json.loads((LAUNCH / 'CODE-PINS.json').read_bytes())
    pins = {name: declared['files'][PREFIX + name] for name in FILES}
    files = {}
    for name in FILES:
        path = root / PREFIX / name
        fixture.save(path, (UPSTREAM / name).read_bytes())
        row = fixture.identity(path)
        assert {k: row[k] for k in ('bytes', 'sha256')} == pins[name]
        files[PREFIX + name] = pins[name]
    prerequisite = deepcopy(declared['word_driver_prerequisite'])
    fixture.save(root / prerequisite['qualification_reference']['path'], QUALIFICATION.read_bytes())
    codes = {'status': 'tiny metadata geometry plus exact qualified current-word sources',
             'publisher_reference_status': 'earned_actual_publisher20_green',
             'word_driver_status': status, 'word_driver_prerequisite': prerequisite, 'files': files}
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


def test_current_inventory_binds_full_source_and_exact_qualified_word_driver():
    candidate = json.loads((LAUNCH / 'CODE-PINS.json').read_bytes())
    source_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    assert candidate['production_source_members'] == source_members and len(source_members) == 114
    assert set(source_members) <= set(candidate['files'])
    for path, pin in candidate['files'].items():
        body = (ROOT/path).read_bytes()
        assert (len(body), hashlib.sha256(body).hexdigest()) == (pin['bytes'], pin['sha256'])
    assert candidate['word_driver_status'] == STATUS
    assert candidate['publisher_reference_status'] == 'earned_actual_publisher20_green'
    assert candidate['word_driver_prerequisite']['driver_reference'] == {
        'path': PREFIX+'driver_candidate.py', **candidate['files'][PREFIX+'driver_candidate.py']}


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


def test_real_default_loader_imports_current_word_driver_parser_and_scorer_without_numeric_execution(tmp_path, monkeypatch):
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
    'earned_actual_publisher20_green',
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


@pytest.mark.parametrize('damage', ['wrong-status', 'wrong-driver'])
def test_coherent_qualification_metadata_cannot_bless_wrong_scope_or_driver(tmp_path, monkeypatch, damage):
    api, root, _, _, fixture, codes = _case(tmp_path, monkeypatch)
    declared = codes['word_driver_prerequisite']['qualification_reference']
    path = root / declared['path']
    value = json.loads(path.read_bytes())
    if damage == 'wrong-status': value['status'] = 'unqualified'
    else: value['driver_reference']['sha256'] = '0' * 64
    row = fixture.save(path, json.dumps(value, sort_keys=True).encode())
    row['path'] = declared['path']
    codes['word_driver_prerequisite']['qualification_reference'] = row
    fixture.save(api.CODE_PINS_PATH, json.dumps(codes, sort_keys=True).encode())
    cp = fixture.identity(api.CODE_PINS_PATH)
    monkeypatch.setattr(api, 'CODE_PINS_PIN', (cp['bytes'], cp['sha256']))
    with pytest.raises(ValueError, match='qualification scope/source'):
        _default(api, root)


def test_genuine_module_import_cannot_change_original_word_qualification(tmp_path, monkeypatch):
    api, root, _, _, _, codes = _case(tmp_path, monkeypatch)
    qualification = root / codes['word_driver_prerequisite']['qualification_reference']['path']
    original_spec = api.importlib.util.spec_from_file_location
    reached = []
    def observed_spec(name, path, *args, **kwargs):
        spec = original_spec(name, path, *args, **kwargs)
        execute = spec.loader.exec_module
        def execute_then_change(module):
            execute(module)
            assert callable(module.run_pair)
            with qualification.open('ab') as stream:
                stream.write(b'\n')
            reached.append(True)
        spec.loader.exec_module = execute_then_change
        return spec
    monkeypatch.setattr(api.importlib.util, 'spec_from_file_location', observed_spec)
    with pytest.raises(ValueError):
        _default(api, root)
    assert reached == [True]
