"""Original native pitch proof conversion; no audio, workers or model calls."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import pytest


@pytest.fixture
def authority():
    path = Path(__file__).with_name('authority.py')
    spec = importlib.util.spec_from_file_location('_transport_schema_authority', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def native_record(path):
    s = path.lstat()
    parents = []
    for parent in reversed(path.parents):
        p = parent.lstat()
        parents.append([str(parent), p.st_dev, p.st_ino, p.st_mode])
    return {'path': str(path), 'bytes': s.st_size,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'role': 'pitch_implementation',
            'physical': [s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                         s.st_size, s.st_mtime_ns, s.st_ctime_ns],
            'parents': parents}


def test_original_installed_closure_converts_without_replacing_native_authority(authority):
    from djai.pyin_frontend import capture_implementation_sources
    from djai.automatic_analysis import POLICY, verify_dependency_closure
    originals = capture_implementation_sources()
    assert len(originals) == 2
    closure = {'policy_version': POLICY, 'full_music_understanding': False,
               'dependencies': [{**row, 'role': 'pitch_implementation'} for row in originals]}
    frozen = deepcopy(closure)
    verify_dependency_closure(closure)
    for row in closure['dependencies']:
        # This is the real pre-fix rejection that prevented controller completion.
        with pytest.raises(ValueError, match='physical authority changed'):
            authority.prove(row)
        converted = authority.prove_automatic_dependency(row)
        assert list(converted['physical'][:7]) == row['physical']
        assert json.loads(authority.encoded(converted['physical'][7])) == list(reversed(row['parents']))
        assert converted['path'] == row['path'] and converted['sha256'] == row['sha256']
        authority.prove(converted)
    assert closure == frozen
    verify_dependency_closure(closure)


def test_same_byte_leaf_replacement_is_refused_without_rebaseline(authority, tmp_path):
    leaf = tmp_path / 'source.py'
    leaf.write_bytes(b'original body\n')
    original = native_record(leaf)
    replacement = tmp_path / 'replacement.py'
    replacement.write_bytes(leaf.read_bytes())
    replacement.replace(leaf)
    with pytest.raises(ValueError, match='physical authority changed'):
        authority.prove_automatic_dependency(original)


def test_changed_content_digest_is_refused_even_with_current_physical_fields(authority, tmp_path):
    leaf = tmp_path / 'source.py'
    leaf.write_bytes(b'original body\n')
    original = native_record(leaf)
    leaf.write_bytes(b'altered! body\n')
    changed = native_record(leaf)
    changed['sha256'] = original['sha256']
    with pytest.raises(ValueError, match='bytes changed'):
        authority.prove_automatic_dependency(changed)


def test_real_parent_replacement_is_refused_without_adopting_new_ancestor(authority, tmp_path):
    directory = tmp_path / 'original'
    directory.mkdir()
    leaf = directory / 'source.py'
    leaf.write_bytes(b'original body\n')
    original = native_record(leaf)
    retained = tmp_path / 'retained'
    directory.rename(retained)
    directory.mkdir()
    (retained / 'source.py').rename(leaf)
    changed = native_record(leaf)
    # Even with a current leaf stamp, the original directory must not be adopted.
    changed['parents'] = original['parents']
    with pytest.raises(ValueError, match='physical authority changed'):
        authority.prove_automatic_dependency(changed)


def test_malformed_native_schema_and_ancestry_order_are_refused(authority, tmp_path):
    leaf = tmp_path / 'source.py'
    leaf.write_bytes(b'original body\n')
    original = native_record(leaf)
    cases = []
    for field in ('parents', 'physical', 'role'):
        row = deepcopy(original); row.pop(field); cases.append(row)
    for field, value in [('physical', original['physical'] + [original['parents']]),
                         ('parents', list(reversed(original['parents']))),
                         ('bytes', True), ('path', 'source.py'),
                         ('sha256', 'g' * 64)]:
        row = deepcopy(original); row[field] = value; cases.append(row)
    row = deepcopy(original); row['physical'][0] = True; cases.append(row)
    row = deepcopy(original); row['parents'][0][1] = True; cases.append(row)
    row = deepcopy(original); row['unexpected'] = 'not admitted'; cases.append(row)
    for row in cases:
        with pytest.raises((ValueError, KeyError)):
            authority.prove_automatic_dependency(row)
    assert native_record(leaf) == original


def test_canonical_closure_still_rejects_changed_installed_original(authority):
    from djai.pyin_frontend import capture_implementation_sources
    from djai.automatic_analysis import POLICY, verify_dependency_closure
    from djai.jobs import WorkerIntegrityError
    originals = capture_implementation_sources()
    assert len(originals) == 2
    closure = {'policy_version': POLICY, 'full_music_understanding': False,
               'dependencies': [{**row, 'role': 'pitch_implementation'} for row in originals]}
    for changed in ('leaf', 'parent'):
        bad = deepcopy(closure)
        if changed == 'leaf': bad['dependencies'][0]['physical'][1] += 1
        else: bad['dependencies'][0]['parents'][0][2] += 1
        with pytest.raises(WorkerIntegrityError):
            verify_dependency_closure(bad)
        with pytest.raises(ValueError):
            authority.prove_automatic_dependency(bad['dependencies'][0])
    verify_dependency_closure(closure)


def test_ordinary_private_authority_retains_existing_verification(authority, tmp_path):
    leaf = tmp_path / 'ordinary.json'
    leaf.write_bytes(b'{}\n')
    original = authority.reference(leaf)
    row = {**original, 'role': 'automatic_map'}
    assert authority.prove_automatic_dependency(row) == original
    leaf.write_bytes(b'[]\n')
    with pytest.raises(ValueError):
        authority.prove_automatic_dependency(row)
