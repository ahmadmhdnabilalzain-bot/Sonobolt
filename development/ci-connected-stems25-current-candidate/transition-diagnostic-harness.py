"""Synthetic fixture only; genuine policy, planner, controls and render lifecycle.

Numeric baseline/decoder/mixing/true-peak boundaries are deliberately controlled.
No genuine JAM-ALT source or annotation is opened by this test harness.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import wave

ROOT = Path(__file__).resolve().parents[2]
CURRENT_FIXTURE_FAMILY = 'transition-diagnostic'
HERE = ROOT / 'development' / 'jam-alt-transition-diagnostic-candidate'
from current_fixture_admission import prepare_current_fixture
RATE = 44100


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def identity(path):
    raw = Path(path).read_bytes()
    return {'path': str(Path(path).resolve()), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, allow_nan=False), encoding='utf-8')
    return identity(path)


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def recordings(root):
    paths = []
    for i in range(2):
        path = root / ('source-' + str(i) + '.wav')
        with wave.open(str(path), 'wb') as stream:
            stream.setnchannels(1); stream.setsampwidth(2); stream.setframerate(8000)
            # Different immutable source bytes; full forty-second real headers.
            for _ in range(40):
                stream.writeframesraw((i + 1).to_bytes(2, 'little') * 8000)
        paths.append(path.resolve())
    return paths


def manual_plan(paths, *, kind='bass_exchange', short_overlap=False):
    starts = [0, round(3.9 * RATE) if short_overlap else 2 * RATE]
    tracks = [{'track_id': 'track-' + str(i + 1).zfill(3),
        'source_path': str(path), 'source_sha256': identity(path)['sha256'],
        'source_start_seconds': 1. if i == 0 else 0.,
        'tempo_multiplier': 1.25 if i == 0 else .8,
        'start_frame': starts[i], 'frames': 4 * RATE if i == 0 else 6 * RATE - starts[i]}
        for i, path in enumerate(paths)]
    edge = {'outgoing_track_id': tracks[0]['track_id'], 'incoming_track_id': tracks[1]['track_id'],
        'start_frame': starts[1], 'frames': 4 * RATE - starts[1], 'technique': kind}
    plan = {'plan_schema_version': 'scheduled-performance-plan-v1', 'sample_rate_hz': RATE,
        'target_frames': 6 * RATE, 'tracks': tracks, 'transitions': [edge],
        'master_fade_in_frames': 0, 'master_fade_out_frames': 0}
    if kind == 'cut_exchange':
        plan['plan_schema_version'] = 'scheduled-performance-plan-v2'
        edge.update(cut_start_frame=3 * RATE, cut_frames=441)
        plan['effect_automation'] = []
    return plan


def effect_plan(paths, kind):
    plan = manual_plan(paths)
    plan['plan_schema_version'] = 'scheduled-performance-plan-v2'
    control = {'kind': kind, 'transition_index': 0, 'track_id': 'track-001',
        'source_sha256': plan['tracks'][0]['source_sha256'], 'start_frame': 5 * RATE // 2,
        'wet_gain': .5}
    if kind == 'echo':
        control.update(prepared_start_frame=5 * RATE // 2, source_frames=RATE // 4,
            delay_frames=RATE // 4, decays=[.5, .25], output_end_frame=13 * RATE // 4)
    else:
        length = RATE; middle = (length - 1) // 2
        control.update(prepared_start_frame=2 * RATE, source_frames=RATE, frames=length,
            position_knots=[{'frame': 0, 'value': 0}, {'frame': middle, 'value': RATE - 1},
                            {'frame': length - 1, 'value': 0}],
            gain_knots=[{'frame': 0, 'value': 0}, {'frame': middle, 'value': .25},
                        {'frame': length - 1, 'value': 0}],
            dry_gain_knots=[{'frame': 0, 'value': 1}, {'frame': RATE // 4, 'value': 0},
                {'frame': 3 * RATE // 4, 'value': 0}, {'frame': length - 1, 'value': 1}],
            half_width=32, output_end_frame=7 * RATE // 2)
    plan['effect_automation'] = [control]
    return plan


def prediction(root, plan):
    from djai.scheduled_render import _validate_plan
    target, tracks, edges, fades, effects = _validate_plan(plan)
    value = {'schema_version': 'jam-alt-transition-prediction-v1', 'label': 'known-example',
        'plan': deepcopy(plan), 'plan_sha256': digest(plan),
        'normalized': {'target_frames': target, 'tracks': tracks, 'transitions': edges,
                       'master_fades': fades, 'effect_automation': effects},
        'scope': 'genuine-control-validation; synthetic metadata fixture, no DSP claim'}
    return write(root / 'prediction.json', value), value


def reference(paths, rows):
    return {'schema_version': 'jam-alt-line-envelope-reference-v1',
        'sources': [{'source_sha256': identity(path)['sha256'], 'duration_seconds': 40.,
                     'lines': [{'line_id': label, 'start_seconds': start, 'end_seconds': end}
                               for label, start, end in lines]}
                    for path, lines in zip(paths, rows)],
        'scope': {'annotation_unit': 'lyric_line_envelope', 'unannotated_time': 'unknown',
                  'development_reuse': True, 'pretraining_overlap': 'unknown',
                  'population_acceptance': False, 'arabic': False}}


class Clock:
    now = 0.
    def __call__(self): return self.now


class NumericAdapters:
    def __init__(self, state): self.state = state
    def resources(self): return {'available_mib': 4096., 'process_tree_mib': 64.}
    def baseline(self, path, cache_root):
        from djai.contracts import validate_report
        self.state['baseline'].append(str(path))
        report = {'schema_version': '0.2.0', 'source': {'sha256': identity(path)['sha256'],
            'duration_seconds': 40.}, 'processing': {'implementation_fingerprint': 'synthetic-baseline'},
            'analysis': {'rhythm': {'status': 'estimated', 'bpm': 120.,
                        'beats_seconds': [i / 2 for i in range(80)]},
                'timbre': {'frames': []}, 'structure': {'boundary_candidates': [], 'repetition': {'pairs': []}}},
            'warnings': [], 'capabilities': [], 'evidence': []}
        if self.state['unsupported']:
            report['analysis']['rhythm'].update(status='unavailable', bpm=None, beats_seconds=[])
        validate_report(report)
        return report
    def validate(self, report):
        from djai.contracts import validate_report
        validate_report(report)
    def discover(self, branch):
        self.state['discover'].append(branch.name)
        return None
    def execute(self, *args, **kwargs): raise AssertionError('No fixture model is installed.')


def connected(tmp_path, monkeypatch):
    prepare_current_fixture(tmp_path, monkeypatch, globals())
    import numpy as np
    import soundfile as sf
    from djai import scheduled_render
    from djai.mix_execution import ExecutionContext
    module = load('_jam_transition_driver_' + tmp_path.name.replace('-', '_'), 'driver_candidate.py')
    module.ROOT = ROOT
    paths = recordings(tmp_path)
    clock = Clock(); clock.now = 0.
    state = {'baseline': [], 'analysis': [], 'plan': [], 'select': [], 'render': [], 'discover': [],
        'reference_open': 0, 'unsupported': False, 'after_analysis': None, 'after_render': None,
        'after_reference': None, 'after_publication': None, 'clock': clock}
    context = ExecutionContext(started_monotonic=0., deadline_monotonic=600.,
        supervisor_guard=lambda: None, clock=clock)
    adapters = NumericAdapters(state)
    refs = reference(paths, [[('fixture-out', 1., 39.)], [('fixture-in', 1., 39.)]])
    reference_ref = write(tmp_path / 'reference.json', refs)
    protocol = {'schema_version': 'jam-alt-transition-protocol-v1', 'duration_seconds': 60.,
        'source_rows': [identity(path) for path in paths], 'reference': reference_ref,
        'source_selection': 'synthetic fixed pair; no authentic JAM-ALT acceptance',
        'allow_pair_substitution': False, 'maximum_renders': 2,
        'limits': {'seconds': 600, 'memory_mib': 3072, 'available_floor_mib': 256}}

    def observe(name, real):
        def call(*args, **kwargs):
            value = real(*args, **kwargs)
            state[name].append({'args': deepcopy(args) if name != 'analysis' else [str(args[0])],
                'kwargs': kwargs, 'value': deepcopy(value)})
            hook = state.get('after_' + name)
            if hook is not None: hook(value)
            return value
        return call

    for key, attr in [('analysis', 'analyze_automatic'), ('plan', 'plan_mix'),
                      ('select', 'select_techniques'), ('render', 'render_scheduled_plan')]:
        monkeypatch.setattr(module, attr, observe(key, getattr(module, attr)))
    real_write = module.atomic_json
    def publish(path, value):
        real_write(path, value)
        if Path(path).name == 'summary.json' and value.get('status') == 'complete_technical_diagnostic':
            if state['after_publication'] is not None: state['after_publication'](path, value)
    monkeypatch.setattr(module, 'atomic_json', publish)

    def zeros(path, frames, subtype='FLOAT'):
        with sf.SoundFile(path, mode='w', samplerate=RATE, channels=2, subtype=subtype) as stream:
            block = np.zeros((min(frames, 32768), 2), dtype=np.float32)
            left = frames
            while left:
                count = min(left, len(block)); stream.write(block[:count]); left -= count
    def prepare(source, destination, *, start_seconds, duration_seconds, tempo):
        frames = round(duration_seconds / tempo * RATE); zeros(destination, frames)
        return {'source_sha256': identity(source)['sha256'], 'frames': frames, 'path': str(destination)}
    def mix(tracks, edges, decks, destination, target, fades, **kwargs):
        assert not kwargs.get('sidecars')
        zeros(destination, target, 'DOUBLE'); return 0.
    def peak(path, duration, sample_peak):
        return {'true_peak_dbfs': None, 'status': 'unavailable'}, identity(path)['sha256']
    monkeypatch.setattr(scheduled_render, 'prepare_deck', prepare)
    monkeypatch.setattr(scheduled_render, '_render_unscaled', mix)
    monkeypatch.setattr(scheduled_render, '_scan_true_peak', peak)

    def read_reference(ref):
        # Reached only after both prediction artifacts exist and both actual
        # renderer lifecycles have returned. These assertions prevent early
        # reference use from masquerading as an integrity regression.
        assert len(state['analysis']) == 2 and len(state['plan']) == len(state['select']) == 1
        assert len(state['render']) == 2
        expected = tmp_path / 'diagnostic' / 'predictions'
        for label in ('baseline', 'candidate'):
            assert (expected / (label + '.json')).is_file()
        assert identity(ref['path']) == reference_ref
        state['reference_open'] += 1
        value = json.loads(Path(ref['path']).read_bytes())
        if state['after_reference'] is not None: state['after_reference'](value)
        return value
    return module, protocol, context, adapters, read_reference, state


def run(case, tmp_path):
    module, protocol, context, adapters, reader, state = case
    return module.run_pair(protocol, tmp_path / 'diagnostic', execution_context=context,
        adapters=adapters, reference_reader=reader)
