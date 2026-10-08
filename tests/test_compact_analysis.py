"""Lossless map formatting through actual source/core/parent metadata contracts.

Only the cloud test invocation constructs the large invented frame inventory.
No original recording, reference text or learned output is a scale fixture.
"""
from copy import deepcopy
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import wave

import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/'src/djai'
LIMIT = 16 * 1024 ** 2
LARGE_ROWS = 14000
OVERSIZE_ROWS = 32000


def _load(monkeypatch, name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    package = importlib.import_module(name.rsplit('.', 1)[0])
    monkeypatch.setattr(package, name.rsplit('.', 1)[1], module, raising=False)
    return module


@pytest.fixture
def subjects(monkeypatch):
    # Real package-qualified imports and the real shared context's lazy lookup.
    # Every replaced public module/attribute is restored by pytest monkeypatch.
    importlib.import_module('djai.automatic_analysis')
    importlib.import_module('djai.mix_job')
    automatic = _load(monkeypatch, 'djai.automatic_analysis', HERE/'automatic_analysis.py')
    core = _load(monkeypatch, 'djai.mix_job', HERE/'mix_job.py')
    return automatic, core


@pytest.fixture
def sources(tmp_path):
    paths = [tmp_path/'synthetic-a.wav', tmp_path/'synthetic-b.wav']
    for index, path in enumerate(paths):
        # Real two-second native WAVs; features below are invented test data.
        sample = (index + 1).to_bytes(2, 'little', signed=True)
        with wave.open(str(path), 'wb') as stream:
            stream.setnchannels(1)
            stream.setsampwidth(2)
            stream.setframerate(8000)
            stream.writeframes(sample * 16000)
    return paths


def _report(path, count):
    from djai.cache import file_hash
    import soundfile as sf
    duration = sf.info(path).duration
    frames = []
    for index in range(count):
        frames.append({
            'time_seconds': duration * index / max(count, 1),
            'rms': 0.0, 'rms_dbfs': -80.0, 'low_band_ratio': 0.0,
            'spectral_centroid_hz': None, 'low_band_energy_ratio': None,
            'onset_strength': 0.0,
            'feature_detail': {'values': [0.0] * 32,
                'status': 'synthetic_scale_only', 'unknown': [None] * 8,
                'coverage_status': 'unvalidated'},
            'alternatives': [{'label': None, 'score': None, 'status': 'unknown'}
                             for _ in range(3)],
        })
    return {
        'schema_version': '0.2.0',
        'source': {'sha256': file_hash(path), 'duration_seconds': duration},
        'analysis': {
            'rhythm': {'status': 'estimated', 'bpm': 120,
                       'beats_seconds': [0., .5, 1., 1.5]},
            'timbre': {'status': 'unavailable', 'frames': frames,
                       'detail': 'Invented finite scale fixture; no learned coverage.'},
            'structure': {'boundary_candidates': [], 'unknown': True},
        },
        'evidence': [], 'capabilities': [],
        'warnings': ['اختبار اصطناعي فقط — unknown detail is retained.'],
        'processing': {},
    }


def _reference_compact(path, value):
    """Explicit fixture boundary, solely to isolate canonical-copy admission."""
    Path(path).write_text(json.dumps(value, ensure_ascii=False, allow_nan=False,
                                    separators=(',', ':')), encoding='utf-8')


def _publish(automatic, source, root, report, *, reference_compact=False):
    from djai.cache import atomic_json
    from djai.contracts import validate_report
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=False)
    manifest, map_path = root/'result.json', root/'analysis.json'
    rows = [{'name': branch.name, 'argument': branch.argument,
             'status': 'unavailable', 'reason': 'synthetic scale fixture',
             'uncertainty': 'unavailable', 'coverage_status': 'unknown'}
            for branch in automatic.BRANCHES]
    report['processing'].update(status='partial', music_understanding_status='partial',
        full_music_understanding=False, automatic_policy=automatic.POLICY,
        automatic_branches=deepcopy(rows), automatic_manifest_path=str(manifest))
    validate_report(report)
    writer = _reference_compact if reference_compact else automatic.write_json
    writer(map_path, report)
    record = {'policy_version': automatic.POLICY, 'status': 'partial',
        'source_path': str(Path(source).resolve()), 'source_sha256': report['source']['sha256'],
        'manifest_path': str(manifest), 'branches': rows, 'full_music_understanding': False,
        'map_path': str(map_path), 'map_sha256': automatic.file_digest(map_path),
        'map_semantic_sha256': automatic.digest(report)}
    atomic_json(manifest, record)
    return {'map': map_path, 'manifest': manifest, 'record': record, 'report': report}


def _sizes(value):
    pretty = len(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2).encode('utf-8'))
    compact = len(json.dumps(value, ensure_ascii=False, allow_nan=False,
                             separators=(',', ':')).encode('utf-8'))
    return pretty, compact


def _equal(left, right):
    # Keep a scale failure from printing megabytes of synthetic report data.
    same = left == right
    assert same, 'Complete parsed values differ; this is not a summary projection.'


def _core_publication(subjects, sources, tmp_path, monkeypatch, count):
    automatic, core = subjects
    monkeypatch.syspath_prepend(str(ROOT/'tests'))
    fixture = importlib.import_module('test_mix_automatic_job')
    actual_core, calls, _, _, now = fixture.automatic_boundary(monkeypatch)
    assert actual_core is core
    publications, budgets = [], []

    def controlled_analysis(path, *, output_root, budget, remaining_tracks):
        budget.guard_analysis()
        budgets.append((budget, remaining_tracks))
        # Large first source, small second source: one generic scaling witness.
        report = _report(path, count if not publications else 3)
        item = _publish(automatic, path, Path(output_root)/('controlled-'+str(len(publications))),
                        report, reference_compact=True)
        publications.append(item)
        now[0] += 1.
        return report

    monkeypatch.setattr(core, 'analyze_automatic', controlled_analysis)
    monkeypatch.setattr(automatic, 'analyze_automatic', controlled_analysis)
    context = fixture.execution_context(now)
    result = core.create_mix(sources, duration_seconds=1.5,
        output_root=tmp_path/'core-jobs', execution_context=context)
    assert len(publications) == 2 and len(calls['render']) == 1, 'Reach the real core render publication.'
    assert result['status'] == 'complete', result.get('error')
    assert budgets[0][0] is budgets[1][0]
    assert [value[1] for value in budgets] == [1, 0]
    context.verify_dependencies()

    from djai.cache import file_hash
    from djai.mix_controller import MixController
    parent = MixController(sources, duration_seconds=1.5, output_root=tmp_path/'parent')
    # Exact source identities form the method's input contract. Process launch,
    # PID ownership and executable provenance are outside this metadata test.
    parent._sources = [{'path': str(path.resolve()), 'sha256': file_hash(path),
                        'size': path.stat().st_size} for path in sources]
    return automatic, parent, result, publications


def test_large_original_writer_retains_every_value_and_enters_real_closure(subjects, sources, tmp_path):
    automatic, _ = subjects
    item = _publish(automatic, sources[0], tmp_path/'original', _report(sources[0], LARGE_ROWS))
    pretty, compact = _sizes(item['report'])
    assert compact < LIMIT < pretty, (compact, LIMIT, pretty)
    # Old indentation fails here inside the actual bounded closure reader.
    closure = automatic.capture_dependency_closure(item['report'], source_path=sources[0], owned_root=tmp_path)
    automatic.verify_dependency_closure(closure)
    assert item['map'].stat().st_size == compact
    saved = json.loads(item['map'].read_text(encoding='utf-8'))
    _equal(saved, item['report'])
    assert automatic.digest(saved) == item['record']['map_semantic_sha256']
    assert len(saved['analysis']['timbre']['frames']) == LARGE_ROWS
    assert all(row['status'] == 'unavailable' for row in saved['processing']['automatic_branches'])


def test_large_canonical_copy_reaches_genuine_parent_metadata_admission(subjects, sources, tmp_path, monkeypatch):
    automatic, parent, result, publications = _core_publication(subjects, sources, tmp_path, monkeypatch, LARGE_ROWS)
    pretty, compact = _sizes(publications[0]['report'])
    assert compact < LIMIT < pretty, (compact, LIMIT, pretty)
    assert publications[0]['map'].stat().st_size == compact
    # This executes the actual parent original/canonical association and cap.
    bound = parent._verify_context_publication(result, Path(result['manifest_path']))
    for copied, original, identity in zip(result['map_paths'], publications, result['execution']['canonical_maps']):
        path = Path(copied)
        assert path in bound and original['map'] in bound
        assert path.stat().st_size <= LIMIT
        saved = json.loads(path.read_text(encoding='utf-8'))
        _equal(saved, original['report'])
        assert automatic.digest(saved) == identity['semantic_sha256']
        assert automatic.file_digest(path) == identity['sha256']
    # Shared/global serializers retain their original indentation contract.
    for name in ('request_path', 'planning_path', 'manifest_path'):
        path = Path(result[name])
        saved = json.loads(path.read_text(encoding='utf-8'))
        expected = json.dumps(saved, ensure_ascii=False, allow_nan=False, indent=2)
        assert path.read_text(encoding='utf-8') == expected


def test_small_same_core_parent_pipeline_is_a_compatibility_control(subjects, sources, tmp_path, monkeypatch):
    _, parent, result, publications = _core_publication(subjects, sources, tmp_path, monkeypatch, 3)
    bound = parent._verify_context_publication(result, Path(result['manifest_path']))
    assert len(publications) == 2 and len(result['map_paths']) == 2
    assert all(Path(path) in bound for path in result['map_paths'])


def test_compact_over_cap_still_fails_genuine_closure_with_integrity_error(subjects, sources, tmp_path):
    from djai.jobs import WorkerIntegrityError
    automatic, _ = subjects
    item = _publish(automatic, sources[0], tmp_path/'oversize',
                    _report(sources[0], OVERSIZE_ROWS), reference_compact=True)
    assert item['map'].stat().st_size > LIMIT
    with pytest.raises(WorkerIntegrityError, match='JSON budget|16 MiB'):
        automatic.capture_dependency_closure(item['report'], source_path=sources[0], owned_root=tmp_path)


@pytest.mark.parametrize('changed', ['original', 'canonical'])
def test_parent_still_rejects_late_bound_map_byte_changes(subjects, sources, tmp_path, monkeypatch, changed):
    from djai.jobs import WorkerIntegrityError
    _, parent, result, publications = _core_publication(subjects, sources, tmp_path, monkeypatch, 3)
    parent._verify_context_publication(result, Path(result['manifest_path']))
    target = publications[0]['map'] if changed == 'original' else Path(result['map_paths'][0])
    original_bytes = target.read_bytes()
    target.write_bytes(original_bytes + b' ')
    with pytest.raises((WorkerIntegrityError, ValueError), match='changed|identity'):
        parent._verify_context_publication(result, Path(result['manifest_path']))


def test_utf8_and_unknown_details_round_trip_without_projection(subjects, sources, tmp_path):
    automatic, _ = subjects
    item = _publish(automatic, sources[0], tmp_path/'utf8', _report(sources[0], 3))
    closure = automatic.capture_dependency_closure(item['report'], source_path=sources[0], owned_root=tmp_path)
    automatic.verify_dependency_closure(closure)
    raw = item['map'].read_bytes()
    assert 'اختبار اصطناعي فقط'.encode('utf-8') in raw
    saved = json.loads(raw)
    _equal(saved, item['report'])
    assert saved['analysis']['timbre']['frames'][-1]['feature_detail']['unknown'] == [None] * 8
    assert saved['processing']['full_music_understanding'] is False


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -float('inf')])
def test_nonfinite_rejection_preserves_target_and_removes_temporary(subjects, tmp_path, value):
    automatic, _ = subjects
    path = tmp_path/'existing.json'
    original = b'{"original":"authority"}'
    path.write_bytes(original)
    with pytest.raises(ValueError):
        automatic.write_json(path, {'nested': [{'value': value}]})
    assert path.read_bytes() == original
    assert not list(tmp_path.glob('existing.json.*.tmp'))


def test_replace_failure_preserves_target_and_removes_temporary(subjects, tmp_path, monkeypatch):
    automatic, _ = subjects
    path = tmp_path/'existing.json'
    original = b'{"original":"authority"}'
    path.write_bytes(original)
    observed = []
    def deny(source, destination):
        observed.append((Path(source), Path(destination)))
        assert Path(source).is_file() and Path(destination) == path
        raise PermissionError('owned injected replace failure')
    monkeypatch.setattr(automatic.os, 'replace', deny)
    with pytest.raises(PermissionError, match='owned injected'):
        automatic.write_json(path, {'value': 'replacement'})
    assert len(observed) == 1 and path.read_bytes() == original
    assert not list(tmp_path.glob('existing.json.*.tmp'))
