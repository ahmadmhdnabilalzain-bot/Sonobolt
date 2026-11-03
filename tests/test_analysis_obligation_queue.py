"""Ten canonical queue software controls; no real models, audio, or subprocesses.

The permanent fixture imports genuine canonical automatic_analysis and points
the genuine create_mix source control at canonical mix_job. Controlled adapters
replace expensive computation; all ten qualified case bodies remain unchanged.
The original source-only release retains its exact116/126 epoch. The retained
v2/v3 fixtures name the intro and independent audit/headroom additions. The v4
successor explicitly adds three installed-refinement source modules and one
permanent test module, yielding124/135. All three population fixtures and every
current Python source/test file are held before imports and reproved; historical
receipts remain unchanged.
"""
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
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _lean(path):
    """The lean pipeline (DJAI-049) is outside this frozen legacy inventory."""
    rel = path.relative_to(ROOT).as_posix()
    return rel.startswith('src/djai/lean/') or rel == 'tests/test_lean.py'


def _stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not path.is_symlink()
    parents = []
    for parent in path.parents:
        p = parent.lstat()
        assert stat.S_ISDIR(p.st_mode) and not parent.is_symlink()
        parents.append((str(parent), p.st_dev, p.st_ino, p.st_mode))
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns, tuple(parents))


def _hold(path):
    before = _stamp(path)
    with path.open('rb') as stream:
        fd = os.fstat(stream.fileno())
        assert (fd.st_dev, fd.st_ino, fd.st_mode, fd.st_nlink, fd.st_size, fd.st_mtime_ns) == before[:6]
        raw = stream.read()
        end = os.fstat(stream.fileno())
        assert (end.st_dev, end.st_ino, end.st_mode, end.st_nlink, end.st_size, end.st_mtime_ns) == before[:6]
    assert _stamp(path) == before
    return path, before, raw


def _load(name, path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    loader.exec_module(module)
    return module


@pytest.fixture
def subject(monkeypatch):
    # The permanent controls always execute canonical source. The internal
    # proposed label retains the already-qualified strict case branches.
    assert os.environ.get('DJAI_QUEUE_TEST_MODE', 'canonical') == 'canonical'
    mode = 'proposed'
    source_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py') if not _lean(p))
    test_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py') if not _lean(p))
    predecessor_hold = _hold(ROOT/'tests/fixtures/queue-source-population.json')
    assert hashlib.sha256(predecessor_hold[2]).hexdigest() == '3f833146e3a198b151198c74571a176292e9c86bf290f74c03b36ed480765dd3'
    predecessor = json.loads(predecessor_hold[2])
    assert predecessor['schema'] == 'djai.queue-source-population.v2'
    population_hold = _hold(ROOT/'tests/fixtures/queue-source-population-v3.json')
    assert hashlib.sha256(population_hold[2]).hexdigest() == '9d4b70f18c78ba3e5cb642a3c399538c283d1b901b039377eec55ecb2e249b74'
    population = json.loads(population_hold[2])
    assert population['schema'] == 'djai.queue-source-population.v3'
    successor = population['successor']
    assert successor['predecessor_fixture'] == 'tests/fixtures/queue-source-population.json'
    assert successor['predecessor_fixture_sha256'] == '3f833146e3a198b151198c74571a176292e9c86bf290f74c03b36ed480765dd3'
    assert successor['predecessor_schema'] == predecessor['schema']
    assert successor['candidate_commit'] == '3843405d16badf710e067d742fc45bab6fa0cbf0'
    assert successor['added_test_members'] == [
        'tests/test_independent_uniform_gain_audit.py',
        'tests/test_uniform_output_headroom.py',
        'tests/test_uniform_output_public_worker.py',
    ]
    assert successor['source_member_count'] == 121
    assert successor['test_member_count'] == 134
    for key in ('baseline_commit', 'baseline_source_members', 'baseline_test_members', 'added_source_members'):
        assert population[key] == predecessor[key]
    assert population['added_test_members'] == predecessor['added_test_members'] + successor['added_test_members']
    assert population['baseline_commit'] == '799b02783963bfb45860f9eb19f8088c885f9ec9'
    base_sources = [row['path'] for row in population['baseline_source_members']]
    base_tests = [row['path'] for row in population['baseline_test_members']]
    assert len(base_sources) == len(set(base_sources)) == 116
    assert len(base_tests) == len(set(base_tests)) == 126
    expected_sources = base_sources + population['added_source_members']
    expected_tests = base_tests + population['added_test_members']
    assert len(expected_sources) == len(set(expected_sources)) == 121
    assert len(expected_tests) == len(set(expected_tests)) == 134
    current_hold = _hold(ROOT/'tests/fixtures/queue-source-population-v4.json')
    assert hashlib.sha256(current_hold[2]).hexdigest() == '89ac4e23249988f7b77fe2b6090739998061ba2e7cdaf52a9cbd398d97626ce2'
    current = json.loads(current_hold[2])
    assert current['schema'] == 'djai.queue-source-population.v4'
    current_successor = current['successor']
    assert current_successor['predecessor_fixture'] == 'tests/fixtures/queue-source-population-v3.json'
    assert current_successor['predecessor_fixture_sha256'] == '9d4b70f18c78ba3e5cb642a3c399538c283d1b901b039377eec55ecb2e249b74'
    assert current_successor['predecessor_schema'] == population['schema']
    assert current_successor['candidate_parent_commit'] == '0e00f66bbe4535a97b37802ef5295d48ffaf69f3'
    assert current_successor['added_source_members'] == [
        'src/djai/drum_refinement.py',
        'src/djai/drum_refinement_model.py',
        'src/djai/drum_refinement_worker.py',
    ]
    assert current_successor['added_test_members'] == ['tests/test_drum_refinement.py']
    assert current_successor['added_members_sha256'] == {'src/djai/drum_refinement.py': '096a864b4d40c89b083c39d9c5bc17fa7611e21ae5cf3775824cb562b610bee4', 'src/djai/drum_refinement_model.py': 'ac91b6f40e5e53597b3950ce6176a18d7b042a4f8ea8a398c0f86cb225213652', 'src/djai/drum_refinement_worker.py': '297cf2b9062ad5011a5c72d594e35799decbf2c08ae34dde43d738f3dfacd09f', 'tests/test_drum_refinement.py': 'fa4c147c558b5ba7dfd644bd0cc4321e926da3bd475c82ad7c2eb638c0eab730'}
    assert current_successor['source_member_count'] == 124
    assert current_successor['test_member_count'] == 135
    for key in ('baseline_commit', 'baseline_source_members', 'baseline_test_members'):
        assert current[key] == population[key]
    assert current['added_source_members'] == population['added_source_members'] + current_successor['added_source_members']
    assert current['added_test_members'] == population['added_test_members'] + current_successor['added_test_members']
    expected_sources = base_sources + current['added_source_members']
    expected_tests = base_tests + current['added_test_members']
    assert len(expected_sources) == len(set(expected_sources)) == 124
    assert len(expected_tests) == len(set(expected_tests)) == 135
    assert source_members == sorted(expected_sources)
    assert test_members == sorted(expected_tests)
    own = ROOT/'tests/test_analysis_obligation_queue.py'
    assert Path(__file__).resolve() == own
    held = [predecessor_hold, population_hold, current_hold] + [_hold(ROOT/name) for name in source_members+test_members]
    automatic = ROOT/'src/djai/automatic_analysis.py'
    caller = ROOT/'src/djai/mix_job.py'
    module = importlib.import_module('djai.automatic_analysis')
    assert Path(module.__file__).resolve() == automatic
    try:
        yield SimpleNamespace(module=module, mode=mode, caller=caller, monkeypatch=monkeypatch)
    finally:
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py') if not _lean(p)) == source_members
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py') if not _lean(p)) == test_members
        for path, stamp, original_raw in held:
            assert _stamp(path) == stamp and path.read_bytes() == original_raw


class Clock:
    def __init__(self): self.now = 0.
    def __call__(self): return self.now


class Adapters:
    def __init__(self, module, clock):
        self.module, self.clock = module, clock
        self.slots, self.calls, self.baselines, self.lookups = {}, [], [], []
        self.unavailable, self.failures = set(), set()
        self.defer_stems = False
        self.costs, self.fatal, self.callback = {}, None, None
        self.charge_discovery = False
        self.resource_charge = 0
        self.first_discovery = True

    def baseline(self, path, cache):
        slot = len(self.baselines)
        self.slots[cache.parent] = slot
        self.baselines.append(str(path))
        self.clock.now += 1.
        return {'source': {'sha256': self.module.file_digest(path), 'duration_seconds': 5.},
                'analysis': {'rhythm': {'status': 'estimated', 'beats_seconds': [1., 2., 3.]}},
                'processing': {'implementation_fingerprint': 'controlled-baseline'},
                'warnings': [], 'capabilities': []}

    def resources(self):
        if self.resource_charge:
            self.clock.now += 2.
            self.resource_charge -= 1
        low = self.defer_stems and self.lookups and self.lookups[-1] == 'stems' and not any(c['name'] == 'notes' for c in self.calls)
        return {'available_mib': 1000. if low else 4096., 'process_tree_mib': 64.}

    def discover(self, branch):
        self.lookups.append(branch.name)
        if self.callback: self.callback()
        if self.charge_discovery and self.first_discovery:
            self.first_discovery = False
            self.clock.now += 7.
            self.resource_charge = 2
        if branch.name in self.unavailable: return None
        return {'selection': branch.name, 'model': {'identity': branch.name}}

    def execute(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        slot = self.slots[folder]
        self.calls.append({'slot': slot, 'name': branch.name, 'timeout': timeout,
                           'start': self.clock(), 'memory_mib': memory_mib,
                           'dependencies': deepcopy(dependencies)})
        if self.fatal: raise self.fatal
        cost = self.costs.get((slot, branch.name), .5)
        assert cost <= timeout, 'Controlled worker cannot exceed its actual grant.'
        self.clock.now += cost
        if (slot, branch.name) in self.failures: raise ValueError('Controlled ordinary failure')
        artifact = {'status': 'complete', 'source_sha256': self.module.file_digest(path),
                    'duration_seconds': 5., 'source_duration_seconds': 5.,
                    'model': deepcopy(selected['model']), 'capability_status': 'estimated',
                    'resources': {'elapsed_seconds': cost, 'peak_process_tree_rss_mib': 32.},
                    'result_path': str(folder/(branch.name+'.json'))}
        if branch.name == 'sound_candidates': artifact['analysis'] = {'model': deepcopy(selected['model'])}
        self.module.write_json(artifact['result_path'], artifact)
        return artifact

    def attach(self, report, branch, artifact):
        result = deepcopy(report)
        result['analysis'][branch.argument] = deepcopy(artifact)
        return result

    def validate(self, report):
        assert len(report['source']['sha256']) == 64
        assert report['source']['duration_seconds'] == 5.


def _case(subject, tmp_path):
    clock = Clock()
    m = subject.module
    budget = m.SharedJobBudget(deadline_monotonic=600., supervisor_guard=lambda: None, clock=clock)
    sources = [tmp_path/'upload-a.bin', tmp_path/'upload-b.bin']
    for i, path in enumerate(sources): path.write_bytes(b'original controlled source '+bytes([i]))
    return SimpleNamespace(subject=subject, clock=clock, budget=budget, adapters=Adapters(m, clock),
                           paths=sources, out=tmp_path/'analysis')


def _run(case):
    m = case.subject.module
    if case.subject.mode == 'legacy':
        return [m.analyze_automatic(path, output_root=case.out, budget=case.budget,
                                   remaining_tracks=1-i, adapters=case.adapters)
                for i, path in enumerate(case.paths)]
    return m.analyze_automatic_pair(case.paths, output_root=case.out, budget=case.budget, adapters=case.adapters)


def _states(reports):
    return [{r['name']: r['status'] for r in p['processing']['automatic_branches']} for p in reports]


def _once(case, count):
    keys = [(c['slot'], c['name']) for c in case.adapters.calls]
    assert len(keys) == len(set(keys)) == count
    assert case.adapters.baselines == [str(p) for p in case.paths]
    assert all(0 < c['timeout'] <= 600 and c['memory_mib'] == 3072 for c in case.adapters.calls)


def test_q1_deferred_first_stems_is_revisited_without_worker_replay(subject, tmp_path):
    c = _case(subject, tmp_path)
    c.adapters.defer_stems = True
    reports = _run(c)
    assert all(s['stems'] == s['sections'] == 'complete' for s in _states(reports))
    _once(c, 14)
    for call in (r for r in c.adapters.calls if r['name'] == 'sections'):
        assert call['dependencies']['stems']['result_path']


def test_q2_pool_reserves_other_startups_and_charges_only_actual_time(subject, tmp_path):
    c = _case(subject, tmp_path)
    c.adapters.costs[(0, 'stems')] = 80.
    reports = _run(c)
    assert c.adapters.calls[0]['start'] == 2.
    assert c.adapters.calls[0]['timeout'] == 407.  # 600 - 90 - 2 - (106 - 5)
    assert c.clock() == 88.5  # two baselines + thirteen half seconds + 80
    assert all(set(s.values()) == {'complete'} for s in _states(reports))
    _once(c, 14)


def test_q3_discovery_and_final_resource_callbacks_consume_original_grant(subject, tmp_path):
    c = _case(subject, tmp_path)
    c.adapters.charge_discovery = True
    _run(c)
    assert c.adapters.calls[0]['start'] == 13.
    assert c.adapters.calls[0]['timeout'] == 396.  # seven registry + two two-second observers
    assert c.budget.deadline == 600. and c.budget.reserve_render == 90.
    _once(c, 14)


def test_q4_dependency_terminal_failures_and_deferred_prerequisites_are_distinct(subject, tmp_path):
    c = _case(subject, tmp_path)
    c.adapters.unavailable.add('sound_candidates')
    c.adapters.failures.add((1, 'notes'))
    c.adapters.defer_stems = True
    states = _states(_run(c))
    assert all(s['sound_candidates'] == 'unavailable' and s['lyrics'] == 'dependency_unavailable' for s in states)
    assert all(s['stems'] == s['sections'] == 'complete' for s in states)
    assert states[0]['notes'] == 'complete' and states[1]['notes'] == 'failed'
    assert not any(r['name'] in {'sound_candidates', 'lyrics'} for r in c.adapters.calls)
    _once(c, 10)


def test_q5_insufficient_pool_is_finite_explicit_and_launches_no_partial_obligation(subject, tmp_path):
    c = _case(subject, tmp_path)
    c.clock.now = 450.
    reports = _run(c)
    assert c.adapters.calls == []  # 58 available cannot reserve 106 startup seconds
    states = _states(reports)
    assert len(states) == 2 and all(len(s) == 7 for s in states)
    assert all(set(s.values()) <= {'deferred_budget', 'dependency_unavailable'} for s in states)
    assert len(c.adapters.lookups) <= 14 * 15
    assert all(p['processing']['full_music_understanding'] is False for p in reports)


def test_q6_fatal_worker_failure_is_never_retried_or_converted_to_partial_success(subject, tmp_path):
    from djai.jobs import WorkerResourceError
    c = _case(subject, tmp_path)
    error = subject.module.FatalAnalysisError('Controlled active-worker resource failure')
    error.__cause__ = WorkerResourceError('Controlled cleanup-complete worker failure')
    c.adapters.fatal = error
    with pytest.raises(subject.module.FatalAnalysisError) as seen: _run(c)
    assert seen.value is error and isinstance(seen.value.__cause__, WorkerResourceError)
    assert len(c.adapters.calls) == 1
    assert all(json.loads(p.read_text())['status'] == 'failed' for p in c.out.glob('automatic-map-*/result.json'))
    assert not list(c.out.glob('automatic-map-*/analysis.json'))
    if subject.mode == 'proposed':
        extra = tmp_path/'foreign'; extra.mkdir()
        foreign = _case(subject, extra)
        original_execute = foreign.adapters.execute
        retained = []
        def replace_then_fail(branch, path, folder, *args):
            manifest = folder/'result.json'
            replacement = folder/'foreign.json'
            raw = manifest.read_bytes()
            replacement.write_bytes(raw)
            replacement.replace(manifest)
            retained.append((manifest, _stamp(manifest), raw))
            return original_execute(branch, path, folder, *args)
        foreign.adapters.execute = replace_then_fail
        foreign.adapters.fatal = error
        with pytest.raises(subject.module.FatalAnalysisError) as seen:
            _run(foreign)
        assert seen.value is error and len(foreign.adapters.calls) == 1
        assert len(retained) == 1
        path, stamp, raw = retained[0]
        assert _stamp(path) == stamp and path.read_bytes() == raw


def test_q7_late_second_map_observer_cannot_change_first_original_source(subject, tmp_path):
    c = _case(subject, tmp_path)
    reached = []
    def mutate():
        if not reached and len(list(c.out.glob('automatic-map-*/analysis.json'))) == 2:
            reached.append(True)
            c.paths[0].write_bytes(b'late first source mutation')
    c.adapters.callback = mutate
    with pytest.raises(subject.module.SourceChanged): _run(c)
    assert reached == [True]
    assert len(c.adapters.calls) == 14


def test_q8_both_obligation_sets_settle_before_any_final_map_is_published(subject, tmp_path):
    c = _case(subject, tmp_path)
    publication_name = '_queue_publish' if subject.mode == 'proposed' else 'write_json'
    original = getattr(subject.module, publication_name)
    publications = []
    def publish(path, value, *args, **kwargs):
        if Path(path).name == 'analysis.json':
            publications.append(len(c.adapters.calls))
            assert len(c.adapters.calls) == 14, 'No early completed map while the other source remains pending.'
        return original(path, value, *args, **kwargs)
    subject.monkeypatch.setattr(subject.module, publication_name, publish)
    reports = _run(c)
    assert publications == [14, 14] and len(reports) == 2
    assert all(json.loads(Path(p['processing']['automatic_manifest_path']).read_text())['status'] == 'partial' for p in reports)


def test_q9_genuine_create_mix_retains_both_closures_before_planning(subject, tmp_path):
    c = _case(subject, tmp_path)
    c.adapters.defer_stems = True
    canonical = importlib.import_module('djai.automatic_analysis')
    if subject.mode == 'proposed':
        subject.monkeypatch.setattr(canonical, 'analyze_automatic_pair', subject.module.analyze_automatic_pair, raising=False)
    job = _load('djai._queue_control_mix_job', subject.caller, subject.monkeypatch)
    def one(path, **kw): return subject.module.analyze_automatic(path, adapters=c.adapters, **kw)
    pair_calls = []
    def pair(paths, **kw):
        pair_calls.append(tuple(paths))
        return subject.module.analyze_automatic_pair(paths, adapters=c.adapters, **kw)
    subject.monkeypatch.setattr(job, 'analyze_automatic', one)
    if subject.mode == 'proposed': subject.monkeypatch.setattr(job, 'analyze_automatic_pair', pair)
    request = {'tracks': [{'track_id': 'upload-'+str(i), 'source_path': str(p),
                'source_sha256': subject.module.file_digest(p), 'source_header': {'duration_seconds': 5.}}
                for i, p in enumerate(c.paths)], 'instructions': {'text': ''}, 'target_frames': 44100}
    request['request_sha256'] = job._digest(request)
    subject.monkeypatch.setattr(job, 'prepare_mix_request', lambda *a, **k: deepcopy(request))
    subject.monkeypatch.setattr(job, 'validate_report', c.adapters.validate)
    from djai.mix_execution import ExecutionContext
    ctx = ExecutionContext(started_monotonic=0., deadline_monotonic=600., supervisor_guard=lambda: None, clock=c.clock)
    ctx._budget = c.budget  # Controlled clock/adapters use this exact genuine budget type.
    plans = []
    def planner(actual_request, reports):
        assert len(ctx._closures) == 2
        assert all(s['stems'] == s['sections'] == 'complete' for s in _states(reports))
        plans.append(deepcopy(reports))
        return {'status': 'unsupported', 'request_sha256': actual_request['request_sha256'],
                'instructions': job.parse_mix_instructions(actual_request['instructions']['text']),
                'reason': 'controlled no-render boundary'}
    subject.monkeypatch.setattr(job, 'plan_mix', planner)
    result = job.create_mix(c.paths, duration_seconds=1., output_root=tmp_path/'jobs', execution_context=ctx)
    assert result['status'] == 'unsupported' and len(plans) == 1
    assert len(result['automatic_analysis']) == len(result['map_paths']) == 2
    assert len(pair_calls) == 1
    ctx.verify_dependencies()
    _once(c, 14)


def test_q10_duplicate_uploads_remain_distinct_and_last_write_cannot_reset_deadline(subject, tmp_path):
    c = _case(subject, tmp_path)
    c.paths[1] = c.paths[0]
    reports = _run(c)
    assert len(reports) == 2
    assert len({r['processing']['automatic_manifest_path'] for r in reports}) == 2
    _once(c, 14)
    second = tmp_path/'deadline'; second.mkdir()
    late = _case(subject, second)
    publication_name = '_queue_publish' if subject.mode == 'proposed' else 'write_json'
    original = getattr(subject.module, publication_name)
    reached = []
    def publish(path, value, *args, **kwargs):
        result = original(path, value, *args, **kwargs)
        if Path(path).name == 'analysis.json' and len(list(late.out.glob('automatic-map-*/analysis.json'))) == 2:
            reached.append(True)
            late.clock.now = 510.
        return result
    subject.monkeypatch.setattr(subject.module, publication_name, publish)
    with pytest.raises(subject.module.BudgetExceeded): _run(late)
    assert reached == [True] and late.budget.deadline == 600.
    if subject.mode == 'proposed':
        for count in (1, 3, 20):
            with pytest.raises(ValueError):
                subject.module.analyze_automatic_pair([c.paths[0]]*count, output_root=tmp_path/'never', budget=c.budget, adapters=c.adapters)
        assert not (tmp_path/'never').exists()
        # Fault placement only: target the second collection-level clock
        # sample after both completed maps. It follows the last old per-session
        # snapshot; all semantic/source assertions above remain independent.
        import inspect
        subject.monkeypatch.setattr(subject.module, publication_name, original)
        third = tmp_path/'clock-observer'; third.mkdir()
        clock_case = _case(subject, third)
        base_clock = clock_case.clock
        samples, changed = [], []
        def clock_observer():
            frame = inspect.currentframe()
            caller = frame.f_back.f_code.co_name
            del frame
            manifests = list(clock_case.out.glob('automatic-map-*/result.json'))
            if caller == 'original_sources' and len(manifests) == 2 and all(
                    json.loads(p.read_text()).get('map_path') for p in manifests):
                samples.append(True)
                if len(samples) == 2:
                    artifact = next(clock_case.out.glob('automatic-map-*/dedicated_voice.json'))
                    artifact.write_bytes(artifact.read_bytes()+b' ')
                    changed.append(artifact)
            return base_clock.now
        clock_case.budget.clock = clock_observer
        with pytest.raises(subject.module.ProvenanceChanged): _run(clock_case)
        assert len(samples) == 2 and len(changed) == 1

        # These callbacks mutate only in-memory semantic objects after the
        # last prior semantic check. Original saved bytes remain unchanged at
        # the fault; the collection must refuse before returning either map.
        for kind in ('report', 'record'):
            root = tmp_path/('semantic-'+kind); root.mkdir()
            semantic_case = _case(subject, root)
            semantic_clock = semantic_case.clock
            samples, mutations = [], []
            def semantic_observer():
                frame = inspect.currentframe()
                caller = frame.f_back
                if caller.f_code.co_name == 'original_sources':
                    live = caller.f_locals['sessions']
                    if len(live) == 2 and all('map_path' in item.record for item in live):
                        samples.append(True)
                        if len(samples) == 2:
                            target = live[0]
                            map_path = target.folder/'analysis.json'
                            record_path = target.folder/'result.json'
                            originals = (map_path.read_bytes(), record_path.read_bytes())
                            if kind == 'report':
                                target.report['warnings'].append('controlled final memory change')
                            else:
                                target.record['limitations'].append('controlled final memory change')
                            unchanged = originals == (map_path.read_bytes(), record_path.read_bytes())
                            mutations.append((kind, map_path, originals[0], unchanged))
                del caller, frame
                return semantic_clock.now
            semantic_case.budget.clock = semantic_observer
            with pytest.raises(subject.module.ProvenanceChanged):
                _run(semantic_case)
            assert len(samples) == 2 and len(mutations) == 1
            observed_kind, saved_path, saved_raw, unchanged = mutations[0]
            assert observed_kind == kind and unchanged is True
            assert saved_path.read_bytes() == saved_raw
            assert len(semantic_case.adapters.calls) == 14
            assert all(json.loads(p.read_text())['status'] == 'failed'
                       for p in semantic_case.out.glob('automatic-map-*/result.json'))
