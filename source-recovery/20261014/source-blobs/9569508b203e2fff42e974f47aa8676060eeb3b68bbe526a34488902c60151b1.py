"""Ten source/ownership software controls; controlled files and computation only."""
from copy import deepcopy
import hashlib
import importlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
from types import ModuleType, SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspaces/djai-engine')
TMP_ROOT = Path('/tmp/djai-discovery-retention-41dd4b09d9ca4fa1998a7bc83e5025f5')
ORIGINAL = ROOT/'development/automatic-discovery-proof-reuse-retention-successor/automatic_analysis.original.py.txt'
METADATA_PATHS = ('controls/CONTROL-MANIFEST.json', 'controls/README.md', 'controls/test_discovery_proof_reuse.py', 'inputs/prior/PRIVATE-CONTROLS.py.txt', 'inputs/prior/PRIVATE-SOURCE-FREEZE.json', 'inputs/prior/PRIVATE-QUALIFIED.json')


def _stamp(path):
    v = path.lstat()
    assert stat.S_ISREG(v.st_mode) and v.st_nlink == 1 and not path.is_symlink()
    parents = []
    for parent in path.parents:
        q = parent.lstat()
        assert stat.S_ISDIR(q.st_mode) and not parent.is_symlink()
        parents.append((str(parent), q.st_dev, q.st_ino, q.st_mode))
    return (v.st_dev, v.st_ino, v.st_mode, v.st_nlink, v.st_size,
            v.st_mtime_ns, v.st_ctime_ns, tuple(parents))


def _hold(path):
    first = _stamp(path)
    with path.open('rb') as stream:
        fd = os.fstat(stream.fileno())
        assert (fd.st_dev, fd.st_ino, fd.st_mode, fd.st_nlink, fd.st_size, fd.st_mtime_ns) == first[:6]
        raw = stream.read()
        fd = os.fstat(stream.fileno())
        assert (fd.st_dev, fd.st_ino, fd.st_mode, fd.st_nlink, fd.st_size, fd.st_mtime_ns) == first[:6]
    assert _stamp(path) == first
    return path, first, raw


def _load(name, path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    loader.exec_module(module)
    return module


@pytest.fixture
def subject(monkeypatch):
    assert HERE == TMP_ROOT/'controls' and HERE.resolve(strict=True) == HERE
    assert ROOT.resolve(strict=True) == ROOT and TMP_ROOT.resolve(strict=True) == TMP_ROOT
    frozen = _hold(HERE/'SOURCE-FREEZE.json')
    freeze = json.loads(frozen[2])
    held = [frozen]
    rows = freeze['owned_files']+freeze['external_files']
    assert len(rows) == freeze['row_count'] == len({r['path'] for r in rows})
    assert freeze['metadata_root'] == str(TMP_ROOT)
    assert {r['path'] for r in rows} == set(METADATA_PATHS) | {ORIGINAL.relative_to(ROOT).as_posix()}
    for row in rows:
        if row['path'] in METADATA_PATHS:
            path = TMP_ROOT/row['path']
        else:
            assert row['path'] == ORIGINAL.relative_to(ROOT).as_posix()
            path = ORIGINAL
        proof = _hold(path)
        assert len(proof[2]) == row['bytes'] and hashlib.sha256(proof[2]).hexdigest() == row['sha256']
        held.append(proof)
    epoch_path = Path(os.environ['DJAI_DISCOVERY_EPOCH_PATH'])
    assert epoch_path == TMP_ROOT/'attempt-41dd4b09d9ca4fa1998a7bc83e5025f5/CURRENT-EPOCH.json'
    assert epoch_path.resolve(strict=True) == epoch_path
    epoch_proof = _hold(epoch_path)
    assert len(epoch_proof[2]) == int(os.environ['DJAI_DISCOVERY_EPOCH_BYTES'])
    assert hashlib.sha256(epoch_proof[2]).hexdigest() == os.environ['DJAI_DISCOVERY_EPOCH_SHA256']
    epoch = json.loads(epoch_proof[2])
    assert epoch['schema'] == 'discovery-retention-current-canonical-epoch-v1'
    assert epoch['status'] == 'retained_current_canonical_epoch'
    assert epoch['row_count'] == len(epoch['rows']) == 242
    assert len({r['path'] for r in epoch['rows']}) == 242
    members = lambda base: sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/base).rglob('*.py'))
    sources, tests = members('src/djai'), members('tests')
    assert sources == epoch['production_source_members'] and len(sources) == 116
    assert tests == epoch['permanent_test_members'] and len(tests) == 126
    assert {r['path'] for r in epoch['rows']} == set(sources+tests)
    assert epoch['changed_rows'] == [freeze['canonical_subject_reference']]
    held.append(epoch_proof)
    for row in epoch['rows']:
        proof = _hold(ROOT/row['path'])
        assert len(proof[2]) == row['bytes'] and hashlib.sha256(proof[2]).hexdigest() == row['sha256']
        held.append(proof)
    canonical_path = ROOT/'src/djai/automatic_analysis.py'
    canonical_proof = next(p for p in held if p[0] == canonical_path)
    expected = freeze['canonical_subject_reference']
    assert len(canonical_proof[2]) == expected['bytes'] == 85159
    assert hashlib.sha256(canonical_proof[2]).hexdigest() == expected['sha256'] == '2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'
    own_members = sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file())
    expected_own = sorted([Path(r['path']).relative_to('controls').as_posix()
                           for r in freeze['owned_files']]+['SOURCE-FREEZE.json'])
    assert own_members == expected_own
    current = importlib.import_module('djai.automatic_analysis')
    assert current is sys.modules['djai.automatic_analysis']
    assert current.__name__ == 'djai.automatic_analysis'
    assert Path(current.__file__).resolve(strict=True) == canonical_path
    assert Path(current.__spec__.origin).resolve(strict=True) == canonical_path
    assert isinstance(current.__loader__, importlib.machinery.SourceFileLoader)
    assert _hold(canonical_path) == canonical_proof
    assert _hold(ORIGINAL) == next(p for p in held if p[0] == ORIGINAL)
    original = _load('_discovery_reuse_original', ORIGINAL, monkeypatch)
    try:
        yield SimpleNamespace(current=current, original=original, monkeypatch=monkeypatch)
    finally:
        assert members('src/djai') == sources and members('tests') == tests
        assert sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file()) == own_members
        assert current is sys.modules['djai.automatic_analysis']
        assert Path(current.__file__).resolve(strict=True) == canonical_path
        assert Path(current.__spec__.origin).resolve(strict=True) == canonical_path
        for path, stamp, raw in held:
            assert _hold(path) == (path, stamp, raw)


class Clock:
    def __init__(self):
        self.now, self.calls, self.hook = 0., 0, None

    def __call__(self):
        self.calls += 1
        if self.hook is not None:
            self.hook()
        return self.now


def _case(module, root, monkeypatch, *, subclass=False):
    root.mkdir()
    source = root/'source.bin'
    source.write_bytes(b'original synthetic source metadata')
    model_root = root/'models'; model_root.mkdir()
    model = model_root/'checkpoint.pt'; model.write_bytes(b'controlled checkpoint bytes')
    manifest = {'name': 'TEST checkpoint', 'bytes': model.stat().st_size,
                'sha256': hashlib.sha256(model.read_bytes()).hexdigest()}
    registry_path = model_root/'manifest.json'
    registry_path.write_text(json.dumps(manifest), encoding='utf-8')
    clock = Clock()
    observations = {'executions': [], 'registry_calls': 0, 'identity_model_reads': 0,
                    'registry_cost': 0., 'capture_cost': 0., 'resource_cost': 0.,
                    'resource_hook': None, 'fatal': None}
    registry = ModuleType('djai.stem_model')
    registry.MODEL_ROOT = model_root
    def installed():
        observations['registry_calls'] += 1
        clock.now += observations['registry_cost']
        saved = json.loads(registry_path.read_text(encoding='utf-8'))
        assert module.file_digest(model) == saved['sha256']
        return model, saved
    registry.installed_stem_model = installed
    monkeypatch.setitem(sys.modules, 'djai.stem_model', registry)
    adapter_type = type('ControlledSubclass', (module.LocalAdapters,), {}) if subclass else module.LocalAdapters
    adapters = adapter_type()
    adapters.baseline = lambda path, cache: {
        'source': {'sha256': module.file_digest(path), 'duration_seconds': 5.},
        'analysis': {}, 'processing': {}, 'warnings': [], 'capabilities': []}
    def resources():
        clock.now += observations['resource_cost']
        if observations['resource_hook'] is not None:
            observations['resource_hook']()
        return {'available_mib': 4096., 'process_tree_mib': 64.}
    adapters.resources = resources
    def execute(branch, path, folder, selected, dependencies, timeout, memory):
        observations['executions'].append({'selection': deepcopy(selected), 'timeout': timeout, 'memory': memory})
        if observations['fatal'] is not None:
            raise observations['fatal']
        clock.now += 5.
        artifact = {'status': 'complete', 'source_sha256': module.file_digest(path),
                    'duration_seconds': 5., 'result_path': str(folder/'stems.json'),
                    'model': deepcopy(selected['model']), 'resources': {'elapsed_seconds': 5.}}
        module.write_json(artifact['result_path'], artifact)
        return artifact
    adapters.execute = execute
    adapters.attach = lambda report, branch, artifact: deepcopy(report)
    adapters.validate = lambda report: None
    budget = module.SharedJobBudget(deadline_monotonic=600., supervisor_guard=lambda: None, clock=clock)
    session = module._AutomaticAnalysisSession(source, 0, root/'output', budget, adapters)
    session.baseline()
    genuine_identity = module._queue_file_identity
    def counted(path):
        proof = genuine_identity(path)
        if Path(path) == model:
            observations['identity_model_reads'] += 1
            clock.now += observations['capture_cost']
        return proof
    monkeypatch.setattr(module, '_queue_file_identity', counted)
    expected = {'selection': 'stems', 'model': manifest,
                'local_assets': [{'path': str(model), 'bytes': model.stat().st_size, 'sha256': manifest['sha256']},
                    {'path': str(registry_path), 'bytes': registry_path.stat().st_size,
                     'sha256': module.file_digest(registry_path)}]}
    return SimpleNamespace(m=module, clock=clock, observations=observations, adapters=adapters,
        session=session, model=model, registry_path=registry_path, source=source, budget=budget, expected=expected)


def _attempt(c):
    return c.session.attempt(3, 0., 510., c.session.verify_source)


def _replace_same(path):
    raw = path.read_bytes(); replacement = path.with_name(path.name+'.foreign')
    replacement.write_bytes(raw); replacement.replace(path)
    return _stamp(path)


def test_d1_builtin_reuses_original_read_and_keeps_exact_selection(subject, tmp_path):
    c = _case(subject.current, tmp_path/'current', subject.monkeypatch)
    c.adapters._discovery_proofs = {c.model: ('forged private attribute',)}
    assert _attempt(c) is True
    assert c.observations['identity_model_reads'] == 1
    assert c.observations['registry_calls'] == 2  # original registry and genuine postworker rediscovery
    selected = c.observations['executions'][0]['selection']
    assert json.dumps(selected, sort_keys=True) == json.dumps(c.expected, sort_keys=True)
    assert set(selected) == {'selection', 'model', 'local_assets'}
    c.session.verify_file_proofs()
    assert c.observations['identity_model_reads'] == 2  # terminal full-byte read remains


def test_d2_same_byte_foreign_inode_before_adoption_is_refused(subject, tmp_path):
    c = _case(subject.current, tmp_path/'current', subject.monkeypatch)
    foreign = []
    def mutate():
        if c.observations['identity_model_reads'] and not foreign:
            foreign.append(_replace_same(c.model))
    c.clock.hook = mutate
    with pytest.raises(c.m.ProvenanceChanged):
        _attempt(c)
    assert not c.observations['executions'] and len(foreign) == 1
    assert _stamp(c.model) == foreign[0]


def test_d3_changed_asset_bytes_before_adoption_are_refused(subject, tmp_path):
    c = _case(subject.current, tmp_path/'current', subject.monkeypatch)
    changed = []
    def mutate():
        if c.observations['identity_model_reads'] and not changed:
            raw = c.model.read_bytes(); c.model.write_bytes(b'X'+raw[1:]); changed.append(c.model.read_bytes())
    c.clock.hook = mutate
    with pytest.raises(c.m.ProvenanceChanged):
        _attempt(c)
    assert not c.observations['executions'] and c.model.read_bytes() == changed[0]


def test_d4_resource_callback_after_adoption_cannot_replace_original_model(subject, tmp_path):
    c = _case(subject.current, tmp_path/'current', subject.monkeypatch)
    foreign = []
    def mutate():
        if c.observations['identity_model_reads'] and not foreign:
            foreign.append(_replace_same(c.model))
    c.observations['resource_hook'] = mutate
    with pytest.raises(c.m.ProvenanceChanged):
        _attempt(c)
    assert not c.observations['executions'] and _stamp(c.model) == foreign[0]


def test_d5_original_source_mutation_during_discovery_remains_fatal(subject, tmp_path):
    c = _case(subject.current, tmp_path/'current', subject.monkeypatch)
    changed = []
    def mutate():
        if c.observations['identity_model_reads'] and not changed:
            c.source.write_bytes(b'foreign original source'); changed.append(True)
    c.clock.hook = mutate
    with pytest.raises(c.m.SourceChanged):
        _attempt(c)
    assert not c.observations['executions'] and c.source.read_bytes() == b'foreign original source'


def test_d6_subclass_and_instance_fake_proofs_never_bypass_original_read(subject, tmp_path):
    for subclass in (False, True):
        c = _case(subject.current, tmp_path/str(subclass), subject.monkeypatch, subclass=subclass)
        forged = deepcopy(c.expected); forged['local_assets'][0]['sha256'] = '0'*64
        c.adapters.discover = lambda branch: deepcopy(forged)
        c.adapters._discovery_proofs = {c.model: ('forged', 'not original', '0'*64)}
        with pytest.raises(c.m.ProvenanceChanged):
            _attempt(c)
        assert c.observations['identity_model_reads'] == 1 and not c.observations['executions']
        assert 'discovery_stage_costs' not in c.session.record['branches'][3]


def test_d7_custom_adapter_clock_and_grant_match_preserved_original(subject, tmp_path):
    observations = []
    for module, label in ((subject.original, 'old'), (subject.current, 'new')):
        c = _case(module, tmp_path/label, subject.monkeypatch, subclass=True)
        c.observations.update(registry_cost=2., capture_cost=3., resource_cost=1.)
        assert _attempt(c) is True
        row = c.session.record['branches'][3]
        assert 'discovery_stage_costs' not in row
        observations.append((c.clock.calls, c.clock.now, row['elapsed_seconds'], row['timeout_seconds'],
                             c.observations['identity_model_reads'], c.observations['registry_calls']))
    assert observations[0] == observations[1]


def test_d8_builtin_stage_costs_use_original_clock_and_reduce_actual_allowance(subject, tmp_path):
    c = _case(subject.current, tmp_path/'current', subject.monkeypatch)
    c.observations.update(registry_cost=2., capture_cost=3., resource_cost=1.)
    assert _attempt(c) is True
    row = c.session.record['branches'][3]
    assert row['timeout_seconds'] == 502.
    assert row['discovery_stage_costs'] == [{'registry_seconds': 2., 'asset_capture_seconds': 3.,
        'discovery_seconds': 5., 'pregrant_seconds': 7., 'grant_to_artifact_retention_seconds': 5.,
        'post_worker_seconds': 3.}]
    assert c.budget.deadline == 600. and c.budget.reserve_render == 90.
    assert c.observations['executions'][0]['timeout'] == 502.

    exhausted = _case(subject.current, tmp_path/'exact-deadline', subject.monkeypatch)
    exhausted.observations['registry_cost'] = 510.
    with pytest.raises(exhausted.m.BudgetExceeded):
        _attempt(exhausted)
    assert exhausted.clock.now == 510. and not exhausted.observations['executions']
    assert exhausted.session.record['branches'][3]['worker_attempts'] == 0
    assert exhausted.m._DISCOVERY_CAPTURE.get() is None
    assert exhausted.budget.deadline == 600. and exhausted.budget.reserve_render == 90.


def test_d9_postworker_registry_and_final_full_byte_proofs_are_retained(subject, tmp_path):
    c = _case(subject.current, tmp_path/'current', subject.monkeypatch)
    assert _attempt(c) is True
    assert c.observations['registry_calls'] == 2
    raw = c.model.read_bytes(); c.model.write_bytes(b'Q'+raw[1:])
    with pytest.raises(c.m.ProvenanceChanged):
        c.session.verify_file_proofs()
    assert c.observations['identity_model_reads'] == 2

    # The new timing callback cannot adopt a foreign returned-artifact owner.
    late = _case(subject.current, tmp_path/'returned-artifact', subject.monkeypatch)
    artifact_path = late.session.folder/'stems.json'
    original_proofs, foreign = [], []
    def replace_returned_artifact():
        if artifact_path.exists() and not foreign:
            original_proofs.append(late.session.file_proofs.get(artifact_path))
            foreign.append(_replace_same(artifact_path))
    late.clock.hook = replace_returned_artifact
    assert _attempt(late) is True
    assert len(foreign) == 1 and original_proofs[0] is not None
    assert late.session.file_proofs[artifact_path] == original_proofs[0]
    with pytest.raises(late.m.ProvenanceChanged):
        late.session.verify_file_proofs()
    assert _stamp(artifact_path) == foreign[0]


def test_d10_primary_fatal_identity_and_discovery_context_cleanup_are_preserved(subject, tmp_path):
    c = _case(subject.current, tmp_path/'current', subject.monkeypatch)
    error = c.m.FatalAnalysisError('controlled original worker failure')
    cause = RuntimeError('controlled underlying worker'); error.__cause__ = cause
    c.observations['fatal'] = error
    with pytest.raises(c.m.FatalAnalysisError) as caught:
        _attempt(c)
    assert caught.value is error and caught.value.__cause__ is cause
    assert len(c.observations['executions']) == 1 and c.m._DISCOVERY_CAPTURE.get() is None
    assert c.session.record['branches'][3]['worker_attempts'] == 1
    assert c.session.record['branches'][3]['status'] == 'pending'
