"""Independent dual-clock controls; cloud execution only, no musical claims."""
import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest

HERE = Path(__file__).parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def put(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True), encoding='utf8')


def renderer_case(tmp_path, monkeypatch, *, peak=-3.1):
    controls = load('separate_clock_original_render_controls', HERE/'test_runner.py')
    R = controls.D
    job, arrays, state = controls.render_seam(tmp_path, monkeypatch, peak=peak)
    frames = len(arrays['source'])
    beats = list(range(11025, frames, 22050))
    report = dict(status='complete', source_sha256=job['inputs']['source']['sha256'],
        source_frames=frames, sample_rate_hz=44100,
        analysis=dict(rhythm=dict(status='estimated', method='synthetic separate observed clock',
            beats_seconds=[x/44100 for x in beats],
            downbeats_seconds=[x/44100 for x in beats[::4]])),
        candidate_analysis=dict(source='synthetic software seam', musical_phase_verified=False,
            musical_acceptance=False, professional_qualified=False, events_composited_or_projected=False))
    grid = R.grid_from_rhythm(report, job['inputs']['source']['sha256'], frames,
                             grid_policy='local_observed')
    report['native_grid'] = grid
    path = tmp_path/'inputs/outro-rhythm.json'
    put(path, report)
    row = dict(path=str(path), sha256=R.identity(path)['sha256'], grid_policy='local_observed')
    captured = dict(cue_grids=[], donor_grids=[], tail_anchors=[], assembly_anchors=[])
    choose, donor, adapter = R.select_vocal_cue, R.select_donor, R.load_adapter
    monkeypatch.setattr(R, 'select_vocal_cue', lambda vocals, g, **kw:
        captured['cue_grids'].append(copy.deepcopy(g)) or choose(vocals, g))
    monkeypatch.setattr(R, 'select_donor', lambda drums, other, g:
        captured['donor_grids'].append(copy.deepcopy(g)) or donor(drums, other, g))
    def dual_adapter(repo, name):
        original = adapter(repo, name)
        if name != 'mvsep-outro-loop':
            return original
        def analyze(*args, **kwargs):
            captured['tail_anchors'].append(copy.deepcopy(kwargs['observed_downbeats_frames']))
            return original.analyze_tail(*args, **kwargs)
        def assemble(*args, **kwargs):
            captured['assembly_anchors'].append(copy.deepcopy(kwargs['observed_downbeats_frames']))
            return original.assemble_outro(*args, **kwargs)
        return SimpleNamespace(analyze_tail=analyze,
            select_tail_entry=lambda *args:dict(entry_frame=893025, previous_bar_frame=804825),
            assemble_outro=assemble)
    return SimpleNamespace(R=R, job=job, arrays=arrays, state=state, report=report,
        grid=grid, path=path, row=row, captured=captured, dual_adapter=dual_adapter)


def test_renderer_explicit_tail_clock_does_not_change_intro_grid_cue_or_donor(tmp_path, monkeypatch):
    x = renderer_case(tmp_path, monkeypatch)
    before = copy.deepcopy(x.job)
    x.job['outro_rhythm'] = x.row
    monkeypatch.setattr(x.R, 'load_adapter', x.dual_adapter)
    answer = x.R.render_saved(x.job, tmp_path/'render')
    assert x.job == dict(before, outro_rhythm=x.row)
    intro = json.loads((tmp_path/'render/GRID.json').read_bytes())
    tail = json.loads((tmp_path/'render/OUTRO-GRID.json').read_bytes())
    assert intro != tail and tail == x.grid
    assert x.captured['cue_grids'] == x.captured['donor_grids'] == [intro]
    assert x.captured['tail_anchors'] == x.captured['assembly_anchors'] == [tail['downbeat_frames'][-13:]]
    assert answer['cue'] == x.state['cue'] and answer['donor'] == x.state['donor']
    assert answer['outro_selection']['entry_frame'] == 893025
    assert answer['outro_clock']['policy'] == 'separate_source_bound_local_outro_clock_v1'
    assert type(answer['outro_clock']['policy_version']) is int and answer['outro_clock']['policy_version'] == 1
    assert answer['outro_clock']['intro_grid_unchanged'] is True
    assert answer['outro_clock']['events_composited_or_projected'] is False
    assert answer['outro_clock']['grid_identity'] == x.R.identity(tmp_path/'render/OUTRO-GRID.json')
    assert len(x.state['masters']) == 1 and answer['single_uniform_gain_no_compression'] is True
    assert answer['musical_acceptance'] is answer['professional_audio_review_passed'] is False


def test_renderer_omitted_tail_clock_preserves_default_route_and_no_new_outputs(tmp_path, monkeypatch):
    x = renderer_case(tmp_path, monkeypatch)
    answer = x.R.render_saved(x.job, tmp_path/'default')
    assert 'outro_clock' not in answer and not (tmp_path/'default/OUTRO-GRID.json').exists()
    assert x.captured['cue_grids'] == x.captured['donor_grids']
    assert answer['cue'] == x.state['cue'] and answer['donor'] == x.state['donor']
    assert answer['outro_selection'] == x.state['selection'] and len(x.state['masters']) == 1


def test_renderer_tail_source_clock_meter_native_grid_and_file_mutations_fail_before_master(tmp_path, monkeypatch):
    faults = ('source', 'frames', 'rate_bool', 'native_grid', 'meter', 'policy', 'file_hash',
              'beat_at_EOF', 'downbeat_at_EOF', 'index_at_count', 'unequal_indices', 'bool_index', 'musical_claim')
    for fault in faults:
        with monkeypatch.context() as patch:
            folder = tmp_path/fault
            folder.mkdir()
            x = renderer_case(folder, patch)
            value = copy.deepcopy(x.report)
            if fault == 'source': value['source_sha256'] = '0'*64
            elif fault == 'frames': value['source_frames'] += 1
            elif fault == 'rate_bool': value['sample_rate_hz'] = True
            elif fault == 'native_grid': value['native_grid']['downbeat_frames'][1] += 1
            elif fault == 'musical_claim': value['candidate_analysis']['musical_acceptance'] = True
            elif fault == 'beat_at_EOF': value['native_grid']['beat_frames'][-1] = len(x.arrays['source'])
            elif fault == 'downbeat_at_EOF': value['native_grid']['downbeat_frames'][-1] = len(x.arrays['source'])
            elif fault == 'index_at_count': value['native_grid']['downbeat_indices'][-1] = len(value['native_grid']['beat_frames'])
            elif fault == 'unequal_indices': value['native_grid']['downbeat_indices'].pop()
            elif fault == 'bool_index': value['native_grid']['downbeat_indices'][0] = False
            elif fault == 'meter':
                beats = value['analysis']['rhythm']['beats_seconds']
                value['analysis']['rhythm']['downbeats_seconds'] = beats[::3]
                value['native_grid'] = x.R.grid_from_rhythm(value, value['source_sha256'],
                    len(x.arrays['source']), grid_policy='local_observed')
            put(x.path, value)
            x.row['sha256'] = x.R.identity(x.path)['sha256']
            if fault == 'policy': x.row['grid_policy'] = 'global'
            if fault == 'file_hash': x.row['sha256'] = '0'*64
            x.job['outro_rhythm'] = x.row
            with pytest.raises(ValueError):
                x.R.render_saved(x.job, folder/'render')
            assert x.state['masters'] == [] and x.captured['cue_grids'] == []
            assert not (folder/'render/export/RESULT.json').exists()


def test_renderer_compatibility_binds_exact_literal_and_preserves_every_other_AST(tmp_path, monkeypatch):
    H = load('separate_clock_retained_compatibility_controls', HERE/'test_retained_demixed_render.py')
    C = H.C
    folder = tmp_path/'engine'
    folder.mkdir()
    monkeypatch.setattr(C, '__file__', str(folder/'render_demixed_retained.py'))
    record = json.loads((HERE/'SEPARATE-TAIL-COMPATIBILITY.json').read_bytes())
    literal = folder/record['literal_predecessor']['path']
    literal.parent.mkdir(parents=True)
    literal.write_bytes((HERE/record['literal_predecessor']['path']).read_bytes())
    current = folder/'runner.py'
    historical = (HERE/'literal-predecessors/runner-with-separate-tail.py.txt').read_bytes()
    assert {'bytes':len(historical), 'sha256':hashlib.sha256(historical).hexdigest()} == record['editing_renderer']
    current.write_bytes(historical)
    config = folder/'SEPARATE-TAIL-COMPATIBILITY.json'
    put(config, record)
    before = {name:dict(bytes=1, sha256='a'*64) for name in
              ('launch', 'normalize', 'diagnose_demixed', 'runner', 'batch_render')}
    before['runner'] = C.identity(literal)
    after = copy.deepcopy(before)
    after['runner'] = C.identity(current)
    result = C.renderer_compatibility(before, after)
    assert result['contract'] == 'separate_local_tail_grid_render_saved_v1'
    assert result['diagnostic_renderer_identity'] == before['runner']
    assert result['editing_renderer_identity'] == after['runner']
    assert result['literal_predecessor_identity'] == C.identity(literal)
    assert result['new_render_behavior_is_not_legacy_actual_qualification'] is True
    assert C.renderer_compatibility(before, before) is None
    current.write_bytes((HERE/'runner.py').read_bytes())
    published = copy.deepcopy(after)
    published['runner'] = C.identity(current)
    assert published['runner'] != record['editing_renderer']
    with pytest.raises(ValueError, match='compatibility_record_invalid'):
        C.renderer_compatibility(before, published)
    current.write_bytes(historical)
    bad = copy.deepcopy(after)
    bad['launch']['sha256'] = '0'*64
    with pytest.raises(ValueError, match='provenance_changed'):
        C.renderer_compatibility(before, bad)
    bad_record = dict(record, policy_version=True)
    put(config, bad_record)
    with pytest.raises(ValueError, match='compatibility_record_invalid'):
        C.renderer_compatibility(before, after)
    put(config, record)
    literal.write_bytes(literal.read_bytes()+b'\n# changed original diagnostic bytes\n')
    with pytest.raises(ValueError, match='literal_predecessor_invalid'):
        C.renderer_compatibility(before, after)
    literal.write_bytes((HERE/record['literal_predecessor']['path']).read_bytes())
    original_current = current.read_bytes()
    string_tree = ast.parse(original_current)
    assert isinstance(string_tree.body[0], ast.Expr) and isinstance(string_tree.body[0].value, ast.Constant)
    string_tree.body[0].value.value += ', type_params=[]'
    current.write_text(ast.unparse(string_tree)+'\n', encoding='utf8')
    string_changed = copy.deepcopy(after)
    string_changed['runner'] = C.identity(current)
    put(config, dict(record, editing_renderer=string_changed['runner']))
    with pytest.raises(ValueError, match='preserved_AST_changed'):
        C.renderer_compatibility(before, string_changed)
    current.write_bytes(original_current)
    tree = ast.parse(current.read_bytes())
    rms = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == '_rms')
    rms.body = ast.parse('return 123.0').body
    current.write_text(ast.unparse(tree)+'\n', encoding='utf8')
    changed = copy.deepcopy(after)
    changed['runner'] = C.identity(current)
    changed_record = dict(record, editing_renderer=changed['runner'])
    put(config, changed_record)
    with pytest.raises(ValueError, match='preserved_AST_changed'):
        C.renderer_compatibility(before, changed)


def clock_documents(source_identity, frames=20*44100):
    beats = list(range(0, frames, 22050))
    native = dict(status='estimated', source_sha256=source_identity['sha256'],
        sample_rate_hz=44100, grid_policy='local_observed', beats_per_bar=4,
        method='synthetic separately retained observed clock', beat_frames=beats,
        downbeat_frames=beats[::4], downbeat_indices=list(range(0,len(beats),4)),
        time_origin_seconds=0)
    grid_identity = dict(bytes=25, sha256='d'*64)
    reference = dict(status='cue_estimator_refused',
        reason_code='earlier_sustained_voice_precedes_supported_local_cue', grid=native)
    provenance = dict(schema='retained_final0_reference_grid_origin_v1',
        original_grid_identity=grid_identity, carrier_diagnostic_run_id=91,
        carrier_reference_report_member='case12/REFERENCE-CUE.json',
        original_cue_status=reference['status'], original_cue_reason=reference['reason_code'],
        musical_phase_verified=False, original_run_conclusion='failure')
    clock = dict(reference_report='case12/REFERENCE-CUE.json', grid_policy='local_observed',
        reference_grid_identity=grid_identity, source_identity=source_identity,
        native_frames=frames, sample_rate_hz=44100, provenance=provenance)
    docs = {'REFERENCE-CUE.json':reference,
        'CUE-COMPARISON.json':{'reference_retained_final0':dict(grid_file_identity=grid_identity,
            report_identity=dict(bytes=50, sha256='e'*64))}}
    return clock, docs


def test_old_reference_cue_is_never_reused_and_origin_clock_source_mutations_refuse():
    H = load('separate_clock_origin_controls', HERE/'test_retained_demixed_render.py')
    C = H.C
    source = dict(bytes=123, sha256='a'*64)
    clock, docs = clock_documents(source)
    authority = dict(actual=dict(run_id=91))
    value = C.separate_outro_rhythm(dict(outro_clock=clock), authority, docs, source, 20*44100)
    assert value['native_grid'] == docs['REFERENCE-CUE.json']['grid']
    assert value['analysis']['rhythm']['beats_seconds'] == [x/44100 for x in value['native_grid']['beat_frames']]
    assert value['candidate_analysis']['original_cue_reused'] is False
    assert value['candidate_analysis']['events_composited_or_projected'] is False
    assert value['candidate_analysis']['origin']['original_run_conclusion'] == 'failure'
    assert 'cue' not in value and value['candidate_analysis']['musical_acceptance'] is False
    for fault in ('source', 'frames', 'rate_bool', 'carrier', 'grid_identity', 'old_cue_reason',
                  'phase_claim', 'grid_source', 'grid_meter', 'grid_frame_bool'):
        bad_clock, bad_docs = copy.deepcopy(clock), copy.deepcopy(docs)
        if fault == 'source': bad_clock['source_identity']['sha256'] = '0'*64
        elif fault == 'frames': bad_clock['native_frames'] += 1
        elif fault == 'rate_bool': bad_clock['sample_rate_hz'] = True
        elif fault == 'carrier': bad_clock['provenance']['carrier_diagnostic_run_id'] += 1
        elif fault == 'grid_identity': bad_clock['reference_grid_identity']['sha256'] = '0'*64
        elif fault == 'old_cue_reason': bad_clock['provenance']['original_cue_reason'] = 'accepted'
        elif fault == 'phase_claim': bad_clock['provenance']['musical_phase_verified'] = True
        elif fault == 'grid_source': bad_docs['REFERENCE-CUE.json']['grid']['source_sha256'] = '0'*64
        elif fault == 'grid_meter': bad_docs['REFERENCE-CUE.json']['grid']['beats_per_bar'] = 2
        else: bad_docs['REFERENCE-CUE.json']['grid']['beat_frames'][0] = False
        with pytest.raises(ValueError):
            C.separate_outro_rhythm(dict(outro_clock=bad_clock), authority, bad_docs, source, 20*44100)


def wrapper_case(tmp_path, monkeypatch, *, fault=None):
    H = load('separate_clock_connected_retained_controls', HERE/'test_retained_demixed_render.py')
    C = H.C
    # Reuse the previously corrected fake network/Git/native seams without
    # changing any existing control file or claiming these bytes are audio.
    x = H.setup_case(tmp_path, monkeypatch, fault=fault if fault == 'peak_high' else None)
    inputs = json.loads((x.case/'INPUTS.json').read_bytes())
    clock, docs = clock_documents(inputs['files']['source'])
    reference = x.case/'REFERENCE-CUE.json'
    put(reference, docs['REFERENCE-CUE.json'])
    comparison = json.loads((x.case/'CUE-COMPARISON.json').read_bytes())
    comparison['reference_retained_final0'] = dict(
        docs['CUE-COMPARISON.json']['reference_retained_final0'], report_identity=C.identity(reference))
    put(x.case/'CUE-COMPARISON.json', comparison)
    diagnostic = json.loads((x.case/'DEMIXED-RESULT.json').read_bytes())
    diagnostic['cue_comparison_identity'] = C.identity(x.case/'CUE-COMPARISON.json')
    put(x.case/'DEMIXED-RESULT.json', diagnostic)
    x.auth['cases']['12']['outro_clock'] = clock
    x.seal()
    renderer = x.modules['runner'].render_saved
    def connected(job, output, **kwargs):
        assert set(job['inputs']) == {'source','drums','bass','other','vocals'}
        assert set(job) == {'inputs','rhythm','outro_rhythm'}
        assert Path(job['outro_rhythm']['path']).name == 'OUTRO-RHYTHM.json'
        tail = json.loads(Path(job['outro_rhythm']['path']).read_bytes())
        assert job['outro_rhythm']['sha256'] == C.identity(job['outro_rhythm']['path'])['sha256']
        binding = json.loads((x.work/'DEMIXED-RENDER-BINDING.json').read_bytes())
        assert binding['separate_outro_clock']['authority'] == clock
        assert tail['native_grid'] == docs['REFERENCE-CUE.json']['grid']
        result = renderer(job, output, **kwargs)
        put(output/'OUTRO-GRID.json', tail['native_grid'])
        result['outro_clock'] = dict(rhythm_identity=C.identity(job['outro_rhythm']['path']),
            grid_identity=C.identity(output/'OUTRO-GRID.json'))
        put(output/'export/RESULT.json', result)
        if fault == 'post_tail': Path(job['outro_rhythm']['path']).write_bytes(b'changed after renderer')
        elif fault == 'post_grid': put(output/'OUTRO-GRID.json',dict(tail['native_grid'], source_sha256='0'*64))
        elif fault == 'missing_result_clock':
            result.pop('outro_clock')
            put(output/'export/RESULT.json', result)
        return result
    monkeypatch.setattr(x.modules['runner'], 'render_saved', connected)
    R = load('separate_clock_failure_projection_renderer', HERE/'runner.py')
    x.modules['runner'].failure_details = R.failure_details
    return C, x


def test_connected_wrapper_requires_fourteenth_pin_passes_one_renderer_and_retains_dual_identities(tmp_path, monkeypatch):
    C, x = wrapper_case(tmp_path, monkeypatch)
    answer = x.run()
    assert answer['status'] == 'rendered_retained_demixed_engineering_candidate'
    assert len(x.state['renderer_calls']) == 1 and x.state['restore_calls'] == 1
    assert len(answer['cleanup_removed_replayable_PCM']) == 7
    assert answer['separate_outro_clock']['grid_identity'] == C.identity(x.work/'render/OUTRO-GRID.json')
    assert answer['separate_outro_clock']['rhythm_identity'] == C.identity(x.work/'OUTRO-RHYTHM.json')
    assert answer['separate_outro_clock']['origin'] == x.auth['cases']['12']['outro_clock']['provenance']
    assert answer['inference_calls'] == answer['provider_requests'] == 0
    assert answer['musical_acceptance'] is answer['professional_qualified'] is False
    with monkeypatch.context() as patch:
        _, bad = wrapper_case(tmp_path/'missing', patch)
        bad.auth['cases']['12']['files'].pop('case12/REFERENCE-CUE.json')
        put(bad.authority, bad.auth)
        bad.state['committed_authority'] = bad.authority.read_bytes()
        admission = json.loads(bad.admission.read_bytes())
        admission['authority_identity'] = C.identity(bad.authority)
        put(bad.admission, admission)
        with pytest.raises(ValueError, match='diagnostic_identity_mismatch'):
            bad.run()
        assert bad.state['renderer_calls'] == [] and bad.state['restore_calls'] == 0


def test_post_renderer_clock_mutations_peak_failure_and_safe_reason_never_accept(tmp_path, monkeypatch):
    for fault in ('post_tail', 'post_grid', 'missing_result_clock', 'peak_high', 'renderer_failure', 'projection_failure'):
        with monkeypatch.context() as patch:
            C, x = wrapper_case(tmp_path/fault, patch, fault=fault)
            if fault in ('renderer_failure', 'projection_failure'):
                def refuse(*args, **kwargs):
                    x.state['renderer_calls'].append('forced refusal')
                    if fault == 'projection_failure':
                        raise ValueError('https://private.invalid/?key=DO_NOT_PERSIST')
                    original_renderer = load('separate_clock_real_trusted_refusal', HERE/'runner.py')
                    original_renderer.validate_pcm(np.zeros((1,1), dtype=np.float32))
                patch.setattr(x.modules['runner'], 'render_saved', refuse)
                if fault == 'projection_failure':
                    patch.delattr(x.modules['runner'], 'failure_details')
            answer = x.run()
            assert answer['status'] == 'retained_demixed_render_refused'
            assert len(x.state['renderer_calls']) == 1 and x.state['cleanup_calls'] == 1
            assert 'exports' not in answer and answer['musical_acceptance'] is False
            if fault == 'renderer_failure':
                assert answer['phase'] == 'unchanged_renderer'
                assert answer['renderer_failure']['reason_code'] == 'invalid_native_stereo_PCM'
                assert answer['renderer_failure']['location']['function'] == 'validate_pcm'
                assert answer['renderer_failure']['location']['is_origin'] is True
            if fault == 'projection_failure':
                assert answer['phase'] == 'unchanged_renderer'
                assert answer['renderer_failure'] == {'reason_code':None, 'location':None}
            assert 'https://' not in json.dumps(answer) and 'DO_NOT_PERSIST' not in json.dumps(answer)


def test_dual_clock_keeps_original_vocal_EOF_unity_and_strict_saved_peak_gate(tmp_path, monkeypatch):
    raw = []
    for pulse in (False, True):
        with monkeypatch.context() as patch:
            folder = tmp_path/str(pulse)
            folder.mkdir()
            x = renderer_case(folder, patch)
            if pulse:
                x.arrays['source'][-400:] += np.float32(.03125)
                x.arrays['vocals'][-400:] += np.float32(.03125)
            x.job['outro_rhythm'] = x.row
            patch.setattr(x.R, 'load_adapter', x.dual_adapter)
            answer = x.R.render_saved(x.job, folder/'render')
            raw.append(x.state['masters'][0]['raw'])
            assert len(x.state['masters']) == 1
            assert answer['outro_join']['vocal_component_gain_before_global'] == 1.0
            assert answer['outro_join']['vocal_component_frames_preserved'] == len(x.arrays['source'])-804825
    delta = raw[1].astype(np.float64)-raw[0].astype(np.float64)
    expected = np.zeros_like(delta)
    # Intro16s replaces original first4s; originalEOF24s maps to output36s.
    expected[(16+24-4)*44100-400:(16+24-4)*44100] = .03125
    assert np.array_equal(delta, expected)
    for coefficient in (0., .5, 2.):
        assert not np.array_equal(delta, expected*coefficient)
    with monkeypatch.context() as patch:
        folder = tmp_path/'peak'
        folder.mkdir()
        x = renderer_case(folder, patch, peak=-2.99)
        x.job['outro_rhythm'] = x.row
        patch.setattr(x.R, 'load_adapter', x.dual_adapter)
        with pytest.raises(ValueError, match='saved_true_peak_ceiling_failed'):
            x.R.render_saved(x.job, folder/'render')
        assert not (folder/'render/export/RESULT.json').exists()
