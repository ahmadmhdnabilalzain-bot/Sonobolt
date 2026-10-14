"""Eight fixed diagnostic controls; artificial tokens and samples, no corpus reads.

Target modules load only during the root-owned cloud pytest execution. These
controls establish descriptive arithmetic and file/lifecycle behavior, never a
musical correction, real runtime admission, or provider qualification.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def _stamp(path):
    item = path.lstat()
    if (path.resolve() != path or path.is_symlink()
            or not stat.S_ISREG(item.st_mode) or item.st_nlink != 1):
        raise AssertionError('Original single-link test source required')
    parents = []
    for parent in path.parents:
        value = parent.lstat()
        assert parent.resolve() == parent and not parent.is_symlink()
        assert stat.S_ISDIR(value.st_mode)
        parents.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return ((item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
             item.st_size, item.st_mtime_ns, item.st_ctime_ns), tuple(parents))


def _file_proof(path):
    original = _stamp(path)
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        fd = os.fstat(stream.fileno())
        assert (fd.st_dev, fd.st_ino, fd.st_mode, fd.st_nlink,
                fd.st_size, fd.st_mtime_ns) == original[0][:6]
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
            count += len(block)
    assert _stamp(path) == original and count == original[0][4]
    return (count, digest.hexdigest(), original)


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    origin_path = HERE / 'SOURCE-ORIGIN.json'
    origin_proof = _file_proof(origin_path)
    origin = json.loads(origin_path.read_bytes())
    assert origin['schema'] == 'artbeat-timing-diagnostic-source-origin-v1'
    assert len(origin['source_members']) == 114
    assert len(origin['test_members']) == 125
    assert set(origin['source_members'] + origin['test_members']) <= set(origin['files'])
    for filename in ('test_timing_controls.py', 'diagnostic_core.py', 'assessment_core.py',
                     'bar_audit.py', 'authority.py', 'measure_diagnostic.py',
                     'original-measure_b03.py.txt'):
        assert (HERE / filename).relative_to(ROOT).as_posix() in origin['files']
    originals = {}
    for name, row in origin['files'].items():
        assert row['path'] == name and not Path(name).is_absolute()
        assert '..' not in Path(name).parts
        path = ROOT / name
        path.resolve().relative_to(ROOT)
        value = _file_proof(path)
        assert value[:2] == (row['bytes'], row['sha256'])
        originals[name] = value

    def check():
        assert _file_proof(origin_path) == origin_proof
        assert sorted(p.relative_to(ROOT).as_posix()
                      for p in (ROOT / 'src/djai').rglob('*.py')) == origin['source_members']
        assert sorted(p.relative_to(ROOT).as_posix()
                      for p in (ROOT / 'tests').glob('test_*.py')) == origin['test_members']
        for name, value in originals.items():
            assert _file_proof(ROOT / name) == value

    check()
    yield
    check()


@pytest.fixture(scope='module')
def subjects(source_epoch):
    loaded = []

    def load(filename):
        name = '_timing_controls_' + uuid.uuid4().hex
        spec = importlib.util.spec_from_file_location(name, HERE / filename)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        loaded.append(name)
        spec.loader.exec_module(module)
        return module

    try:
        yield SimpleNamespace(core=load('diagnostic_core.py'),
                              score=load('assessment_core.py'),
                              bar=load('bar_audit.py'),
                              authority=load('authority.py'),
                              measure=load('measure_diagnostic.py'))
    finally:
        for name in reversed(loaded):
            sys.modules.pop(name, None)


def _q(value):
    value = Fraction(value)
    return {'numerator': value.numerator, 'denominator': value.denominator}


def _describe(subjects, reference, predicted, duration):
    return subjects.core.describe_events(reference, predicted, duration,
                                         subjects.score.match_timestamp_agreement)


def _ledger(subjects, path):
    path.mkdir()
    source = path / 'original-test-source.txt'
    source.write_bytes(b'explicit artificial source authority\n')
    helper = subjects.measure._helper()
    retained = {}
    row = helper['retain'](source, retained)
    runtime = {'files': [row], 'scope': 'TEST-only miniature file ledger'}
    authority = subjects.authority.AuthorityLedger(helper, retained, runtime, [source])
    return SimpleNamespace(h=helper, retained=retained, authority=authority,
                           source=source, root=path)


def _saved_clock():
    frames = 44101  # Odd native extent: the ceil-resample residual is observable.
    native = {'frames': frames, 'sample_rate_hz': 44100, 'channels': 2}
    source = {'path': '/TEST/original.wav', 'bytes': 176448, 'sha256': '1' * 64}
    model = {'path': '/TEST/original-checkpoint', 'bytes': 17, 'sha256': '2' * 64}
    capacity = {'status': 'capacity_complete', 'native_clock': native,
                'source_reference': source}
    prediction = {'status': 'prediction_complete', 'native_clock': deepcopy(native),
                  'source_reference': deepcopy(source), 'model_reference': model,
                  'raw_beats_seconds': [0.0, 0.5, 1.0, 1.02],
                  'beats_seconds': [0.0, 0.5, 1.0]}
    count = (frames + 881) // 882
    logits = {'native_clock': deepcopy(native), 'source_reference': deepcopy(source),
              'model_reference': deepcopy(model), 'fps': 50,
              'analysis_sample_rate_hz': 22050, 'actual_analysis_samples': (frames + 1) // 2,
              'feature_clock': 'official frame k at k/50 seconds; no duration-ratio fit',
              'beat_logits': [0.0] * count, 'downbeat_logits': [0.0] * count}
    return capacity, prediction, logits


def test_D1_identity_and_ties(subjects):
    refs = (Fraction(0), Fraction(1, 10), Fraction(1, 2), Fraction(1))
    preds = (Fraction(1, 20), Fraction(13, 100), Fraction(1, 2), Fraction(1))
    result = _describe(subjects, refs, preds, Fraction(2))
    assert result['matches'] == [
        {'reference_index': i, 'prediction_index': i, 'residual_seconds': _q(delta)}
        for i, delta in enumerate((Fraction(1, 20), Fraction(3, 100), 0, 0))]
    assert result['original_scores'] == subjects.score.match_timestamp_agreement(refs, preds)
    assert result['original_scores']['f1'] == 1.0
    assert result['original_scores']['matched_mean_absolute_residual_seconds'] == 0.02
    tied = result['prediction_nearest'][0]['nearest']
    assert [r['other_index'] for r in tied] == [0, 1]
    assert [r['value_minus_other_seconds'] for r in tied] == [_q(Fraction(1, 20)), _q(Fraction(-1, 20))]
    assert result['reference_phase'][0]['status'] == 'unknown_no_bracketing_interval'
    assert result['reference_phase'][1]['fraction'] == _q(Fraction(5, 8))
    assert result['reference_phase'][2]['fraction'] == _q(0)
    assert result['reference_phase'][3]['status'] == 'final_endpoint_no_following_interval'
    assert result['reference_phase'][3]['fraction'] is None
    empty = _describe(subjects, (Fraction(1),), (), Fraction(2))
    assert empty['reference_nearest'][0]['status'] == 'unknown_empty_other'
    assert empty['matches'] == [] and empty['prediction_intervals'] == []
    assert empty['reference_phase'][0]['status'] == 'unknown_no_bracketing_interval'
    assert result['reference_nearest_sign'] == 'reference_minus_prediction'
    assert result['prediction_nearest_sign'] == 'prediction_minus_reference'
    assert result['origin_or_phase_diagnosis'] == result['provider_qualification'] == 'unknown'


def test_D2_fixed_offset(subjects):
    refs = tuple(Fraction(i, 2) for i in range(4))
    preds = tuple(t + Fraction(1, 4) for t in refs)
    result = _describe(subjects, refs, preds, Fraction(2))
    assert result['original_scores'] == subjects.score.match_timestamp_agreement(refs, preds)
    assert result['original_scores']['true_positive'] == 0
    assert result['original_scores']['f1'] == 0.0 and result['matches'] == []
    assert result['prediction_nearest'][0]['time_seconds'] == _q(Fraction(1, 4))
    assert [r['value_minus_other_seconds'] for r in result['prediction_nearest'][0]['nearest']] == [
        _q(Fraction(1, 4)), _q(Fraction(-1, 4))]
    assert result['reference_phase'][1]['fraction'] == _q(Fraction(1, 2))
    assert [r['duration_seconds'] for r in result['prediction_intervals']] == [_q(Fraction(1, 2))] * 3
    assert result['origin_or_phase_diagnosis'] == result['provider_qualification'] == 'unknown'
    assert not any(k in result for k in ('corrected_score', 'best_shift', 'offset', 'winning_clock'))


def test_D3_density_transition(subjects):
    refs = tuple(Fraction(i, 2) for i in range(7))
    preds = (Fraction(0), Fraction(1, 2), Fraction(1), Fraction(2), Fraction(3))
    result = _describe(subjects, refs, preds, Fraction(3))
    assert result['original_scores']['true_positive'] == 5
    assert result['original_scores']['reference_count'] == 7
    assert result['original_scores']['prediction_count'] == 5
    assert result['original_scores']['f1'] == 5 / 6
    assert [(r['reference_index'], r['prediction_index']) for r in result['matches']] == [
        (0, 0), (1, 1), (2, 2), (4, 3), (6, 4)]
    assert [r['duration_seconds'] for r in result['prediction_intervals']] == [
        _q(Fraction(1, 2)), _q(Fraction(1, 2)), _q(1), _q(1)]
    assert [r['duration_seconds'] for r in result['reference_intervals']] == [_q(Fraction(1, 2))] * 6
    thirds = result['native_thirds']
    assert [r['reference_indices'] for r in thirds] == [[0, 1], [2, 3], [4, 5, 6]]
    assert [r['prediction_indices'] for r in thirds] == [[0, 1], [2], [3, 4]]
    assert [r['right_endpoint_inclusive'] for r in thirds] == [False, False, True]
    assert result['origin_or_phase_diagnosis'] == result['provider_qualification'] == 'unknown'


def test_D4_native_clock_and_source(subjects, tmp_path):
    capacity, prediction, logits = _saved_clock()
    valid = subjects.core.validate_saved_clock(capacity, prediction, logits)
    assert valid['native_duration_seconds'] == _q(Fraction(44101, 44100))
    assert valid['analysis_minus_native_duration_seconds'] == _q(Fraction(1, 44100))
    assert valid['no_retiming'] is True and valid['original_input_pcm_equality'] == 'not_measured'
    variants = []
    for role in ('source', 'native', 'analysis', 'shape', 'finite', 'projection'):
        c, p, l = deepcopy((capacity, prediction, logits))
        if role == 'source':
            l['source_reference']['sha256'] = '3' * 64
        elif role == 'native':
            p['native_clock']['frames'] += 1
        elif role == 'analysis':
            l['actual_analysis_samples'] -= 1
        elif role == 'shape':
            l['downbeat_logits'].pop()
        elif role == 'finite':
            l['beat_logits'][1] = float('nan')
        else:
            p['beats_seconds'].append(1.02)
        variants.append((role, c, p, l))
    for role, c, p, l in variants:
        state = _ledger(subjects, tmp_path / role)
        reads = []

        def observe(identity):
            subjects.core.validate_saved_clock(c, p, l)
            return {'id': identity, 'status': 'observation_complete'}

        observers = {identity: (lambda identity=identity: observe(identity)) for identity in subjects.core.IDS}
        with pytest.raises(ValueError):
            subjects.measure.collect_before_reference(
                observers, state.authority,
                lambda identity, value: subjects.measure.publish_observation_record(
                    state.root / (identity + '.json'), value, state.retained),
                lambda identity: reads.append(identity), lambda *args: None)
        assert reads == [] and not (state.root / '02.json').exists()

    # Actual official preprocessing on synthetic analysis buffers, without a
    # checkpoint or learned forward. These are declared shape controls only.
    # Pin the installed producer/delegate source before target imports and keep
    # its original byte/physical epoch through the entire controlled operation.
    site = ROOT / '.venv/lib/python3.11/site-packages'
    assert Path(sys.prefix).resolve() == ROOT / '.venv'
    producer_pins = {
        'beat_this/inference.py': (12781, 'ccccff4665399b931ebf181b73d264a6ad64fc1fe8acb4d3b950df825c47ce2d'),
        'beat_this/preprocessing.py': (1767, '5aaeefa811c2fd1340c8a45233af4c2e814720b65c2124e59e78538fed03b3bc'),
        'torchaudio/transforms/_transforms.py': (86938, '99fc0c34a35dae389aa45bbdd9b0eb50e106fc9af0ed6bd99ae2437ecd619328'),
        'torchaudio/functional/functional.py': (96181, 'dc8fd834e1ddf852bf4934adabba88b1524fbd4c0690d37aa10ca24cb1897bfb'),
        'torch/functional.py': (88875, 'aabc3c345c7670842c2537284139ac398fb7d80cb9f515c1ed04ac692399e962'),
    }
    producer_originals = {}
    for relative, expected in producer_pins.items():
        original = _file_proof(site / relative)
        assert original[:2] == expected
        producer_originals[relative] = original
    try:
        import importlib
        import torch
        import torchaudio
        from beat_this.preprocessing import LogMelSpect

        for relative in producer_pins:
            if relative == 'beat_this/inference.py':
                continue  # Provenance only: do not load its model constructor.
            module_name = relative[:-3].replace('/', '.')
            module = importlib.import_module(module_name)
            assert Path(module.__file__).resolve() == site / relative
        assert torch.__version__.split('+')[0] == torchaudio.__version__.split('+')[0] == '2.8.0'
        transform = LogMelSpect(device='cpu')
        assert transform.spect_class.sample_rate == 22050
        spectrogram = transform.spect_class.spectrogram
        assert (spectrogram.n_fft, spectrogram.hop_length, spectrogram.pad,
                spectrogram.center, spectrogram.pad_mode) == (1024, 441, 0, True, 'reflect')
        # Native metadata and analysis samples are explicit TEST inputs. No
        # decoder/resampling operation or original-input PCM equality is claimed.
        for frames, analysis_count, expected_count, residual, expected_projection in (
                (44100, 22050, 51, 0, [0.0, 0.5, 1.0]),
                (44102, 22051, 51, 0, [0.0, 0.5, 1.0]),
                (44099, 22050, 51, Fraction(1, 44100), [0.0, 0.5]),
                (44101, 22051, 51, Fraction(1, 44100), [0.0, 0.5, 1.0])):
            spect = transform(torch.zeros(analysis_count, dtype=torch.float32))
            assert tuple(spect.shape) == (expected_count, 128)
            assert torch.isfinite(spect).all()
            c, p, l = deepcopy((capacity, prediction, logits))
            for row in (c, p, l):
                row['native_clock']['frames'] = frames
            l['actual_analysis_samples'] = analysis_count
            l['beat_logits'] = [0.0] * spect.shape[0]
            l['downbeat_logits'] = [0.0] * spect.shape[0]
            p['beats_seconds'] = expected_projection
            value = subjects.core.validate_saved_clock(c, p, l)
            assert value['logit_count'] == expected_count
            assert value['native_duration_seconds'] == _q(Fraction(frames, 44100))
            assert value['analysis_duration_seconds'] == _q(Fraction(analysis_count, 22050))
            assert value['analysis_minus_native_duration_seconds'] == _q(residual)
            assert value['no_retiming'] is True
            assert value['original_input_pcm_equality'] == 'not_measured'
            for wrong_count in (expected_count - 1, expected_count + 1):
                wrong = deepcopy(l)
                wrong['beat_logits'] = [0.0] * wrong_count
                wrong['downbeat_logits'] = [0.0] * wrong_count
                with pytest.raises(ValueError, match='Original saved finite logit extent differs'):
                    subjects.core.validate_saved_clock(c, p, wrong)
    finally:
        for relative, original in producer_originals.items():
            assert _file_proof(site / relative) == original


def test_D5_feature_channel_and_boundaries(subjects):
    import numpy as np
    samples = np.zeros((16000, 2), dtype=np.float64)
    samples[6500, :] = [1.0, -1.0]
    samples[10000, :] = [0.5, -0.5]
    assert np.array_equal(samples.mean(axis=1), np.zeros(16000))
    result = subjects.core.channel_features(samples, 44100, subjects.bar)
    left, right = result['channels']
    assert left == right  # Magnitude features survive opposite stereo polarity.
    assert any(v > 0 for row in left['frames'] if row['novelty'] is not None for v in row['novelty'])
    assert [r['center_frame'] for r in result['frames']] == list(range(2048, 16000 - 2048 + 1, 882))
    assert result['frames'][0]['novelty'] is None
    assert [r['novelty'] for r in result['frames']] == [r['novelty'] for r in left['frames']]
    count = (16000 + 881) // 882
    beat = [0.0] * count
    beat[4] = beat[8] = 3.0
    logits = {'beat_logits': beat, 'downbeat_logits': [0.0] * count}
    support = subjects.core.event_support(
        (Fraction(0), Fraction(11, 100), Fraction(3, 25), Fraction(16000, 44100)),
        logits, result, subjects.bar)
    assert support[1]['logit_index'] == 5  # Exact half-grid tie goes to the lower index.
    assert support[1]['logit_time_residual_seconds'] == _q(Fraction(1, 100))
    assert [p['index'] for p in support[2]['heads']['beat_logits']['nearest_peaks']] == [4, 8]
    assert [p['peak_minus_event_seconds'] for p in support[2]['heads']['beat_logits']['nearest_peaks']] == [
        _q(Fraction(-1, 25)), _q(Fraction(1, 25))]
    for edge in (support[0], support[-1]):
        assert edge['acoustic_channels'] == [None, None]
        assert edge['acoustic_mean'] is None and edge['acoustic_informative_bands'] is None
        assert edge['heads']['beat_logits']['status'] == 'unknown_incomplete_native_neighborhood'
    assert result['feature_centers_are_onsets'] is False and result['musical_qualification'] == 'unknown'
    assert all(row['provider_qualification'] == 'unknown' for row in support)


def test_D6_silence_and_constant_logits(subjects):
    import numpy as np
    features = subjects.core.channel_features(np.zeros((16000, 2)), 44100, subjects.bar)
    assert all(row['rms'] == 0.0 for channel in features['channels'] for row in channel['frames'])
    assert all(row['novelty'] == [0.0, 0.0, 0.0] for row in features['frames'][1:])
    count = (16000 + 881) // 882
    logits = {'beat_logits': [2.0] * count, 'downbeat_logits': [-2.0] * count}
    assert subjects.bar.maxima(logits['beat_logits']) == subjects.bar.maxima(logits['downbeat_logits']) == []
    row, = subjects.core.event_support((Fraction(6460, 44100),), logits, features, subjects.bar)
    assert row['acoustic_mean']['mean'] == [0.0, 0.0, 0.0]
    assert row['acoustic_informative_bands'] == [False, False, False]
    assert row['heads']['beat_logits']['values'] == [2.0, 2.0, 2.0]
    assert row['heads']['downbeat_logits']['values'] == [-2.0, -2.0, -2.0]
    assert row['heads']['beat_logits']['nearest_peaks'] == row['heads']['downbeat_logits']['nearest_peaks'] == []
    assert row['provider_qualification'] == features['musical_qualification'] == 'unknown'
    assert not any(k in row for k in ('beat_absent', 'vocal_absent', 'qualified', 'winning_clock'))


def test_D7_all_eight_reference_barrier(subjects, tmp_path):
    state = _ledger(subjects, tmp_path / 'ordered')
    log, published = [], []
    ids = subjects.core.IDS
    clock = {'frames': 44100, 'sample_rate_hz': 44100, 'channels': 2}

    def observe(identity):
        log.append(('observe', identity))
        assert not any(kind == 'read' for kind, _ in log)
        return {'id': identity, 'status': 'observation_complete', 'times': [0.0, 0.5]}

    def publish(identity, value):
        ref = subjects.measure.publish_observation_record(
            state.root / (identity + '-observation.json'), value, state.retained)
        published.append(ref)
        log.append(('publish', identity))
        return ref

    def read(identity):
        state.authority.require_reference_gate()
        assert len(published) == 8
        assert [row['path'] for row in published] == [str(state.root / (i + '-observation.json')) for i in ids]
        for row in published:
            assert state.h['read_json'](row, state.retained)['status'] == 'observation_complete'
        log.append(('read', identity))
        return subjects.score.parse_reference(b'0\n0.5\n', clock)

    def compare(identity, reference, value):
        return {'id': identity, **_describe(subjects, reference,
                     subjects.score.prediction_times(value['times'], clock), Fraction(1))}

    result = subjects.measure.collect_before_reference(
        {i: (lambda i=i: observe(i)) for i in ids}, state.authority, publish, read, compare)
    assert result['observation_references'] == published
    assert [r['id'] for r in result['cases']] == list(ids)
    assert all(r['original_scores']['true_positive'] == 2 for r in result['cases'])
    assert log[:16] == [row for i in ids for row in (('observe', i), ('publish', i))]
    assert log[16:] == [('read', i) for i in ids]
    # A reached final observer mutates an originally retained source. The
    # genuine all-eight full proof must block the first reference access.
    damaged = _ledger(subjects, tmp_path / 'damaged')
    reads, reached = [], []

    def damaged_observe(identity):
        if identity == ids[-1]:
            reached.append(identity)
            damaged.source.write_bytes(b'late TEST mutation\n')
        return {'id': identity, 'status': 'observation_complete'}

    with pytest.raises(ValueError):
        subjects.measure.collect_before_reference(
            {i: (lambda i=i: damaged_observe(i)) for i in ids}, damaged.authority,
            lambda i, value: subjects.measure.publish_observation_record(
                damaged.root / (i + '.json'), value, damaged.retained),
            lambda i: reads.append(i), lambda *args: None)
    assert reached == [ids[-1]] and reads == []
    assert all((damaged.root / (i + '.json')).is_file() for i in ids)


def test_D8_terminal_authority(subjects, tmp_path):
    record = {'status': 'diagnostic_complete', 'provider_qualification': 'unknown', 'TEST': True}
    positive = _ledger(subjects, tmp_path / 'complete')
    positive.authority.full('before_reference')
    ref = subjects.measure.publish_complete(record, positive.root, positive.retained,
                                           lambda: positive.h['proof'](positive.retained), positive.authority)
    positive.authority.require_terminal()
    assert positive.h['read_json'](ref, positive.retained) == record
    for kind in ('source_mutation', 'foreign_replacement'):
        state = _ledger(subjects, tmp_path / kind)
        state.authority.full('before_reference')
        result = state.root / 'results.json'
        reached = []
        foreign = state.root / 'foreign.json'
        foreign_bytes = b'{"independent_foreign_owner":true}'
        if kind == 'foreign_replacement':
            foreign.write_bytes(foreign_bytes)
            foreign_owner = _stamp(foreign)[0][:3]

        def proof():
            if str(result) in state.retained and not reached:
                assert result.read_bytes() == state.h['encode'](record)
                reached.append('after_original_publication_and_retention')
                if kind == 'source_mutation':
                    state.source.write_bytes(b'late original source corruption\n')
                else:
                    os.replace(foreign, result)
            state.h['proof'](state.retained)

        with pytest.raises(ValueError, match='Original authority changed|cannot be rebased'):
            subjects.measure.publish_complete(record, state.root, state.retained, proof, state.authority)
        assert reached == ['after_original_publication_and_retention']
        if kind == 'source_mutation':
            assert not result.exists()
        else:
            assert result.read_bytes() == foreign_bytes
            assert _stamp(result)[0][:3] == foreign_owner
        with pytest.raises(ValueError):
            state.authority.require_terminal()
    # The production callback may prove critical leaves and observe its
    # inherited context. It must finish before the final broad runtime barrier.
    # A noncritical original row makes this distinction observable rather than
    # accidentally testing only the already-covered critical-source path.
    for mutate in (False, True):
        owned = tmp_path / ('broad_mutation' if mutate else 'terminal_order')
        owned.mkdir()
        critical = owned / 'critical-test-source.txt'
        broad = owned / 'noncritical-test-runtime.txt'
        critical.write_bytes(b'original critical TEST authority\n')
        broad.write_bytes(b'original noncritical TEST runtime authority\n')
        h = subjects.measure._helper()
        retained = {}
        rows = [h['retain'](path, retained) for path in (critical, broad)]
        runtime = {'files': rows, 'scope': 'TEST-only two-file terminal ledger'}
        authority = subjects.authority.AuthorityLedger(h, retained, runtime, [critical])
        context = {'scope': 'fixed artificial TEST context', 'original_grant_token': 600}
        original_context = h['encode'](context)
        authority.full('before_reference')
        result = owned / 'results.json'
        reached = []

        def observing_proof():
            assert authority._phase != 'terminal_full_proved'
            if str(result) in retained and 'post_publication' not in reached:
                assert result.read_bytes() == h['encode'](record)
                reached.append('post_publication')
                if mutate:
                    broad.write_bytes(b'reached late noncritical TEST runtime mutation\n')
            authority.stage()

        def pure_seal():
            authority.require_terminal()
            assert h['encode'](context) == original_context
            reached.append('pure_terminal_seal')

        if mutate:
            with pytest.raises(ValueError, match='Original authority changed|cannot be rebased'):
                subjects.measure.publish_complete(
                    record, owned, retained, observing_proof, authority, pure_seal=pure_seal)
            assert reached == ['post_publication']
            assert not result.exists()
            with pytest.raises(ValueError):
                authority.require_terminal()
        else:
            ref = subjects.measure.publish_complete(
                record, owned, retained, observing_proof, authority, pure_seal=pure_seal)
            assert reached == ['post_publication', 'pure_terminal_seal']
            authority.require_terminal()
            assert h['read_json'](ref, retained) == record
