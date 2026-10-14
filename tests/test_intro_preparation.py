"""Actual evidence-to-WAV preparation and public command; no model or API."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


def module():
    spec = importlib.util.find_spec('djai.intro_preparation')
    assert spec is not None, 'Reusable intro preparation workflow is missing'
    from djai import intro_preparation
    return intro_preparation


@pytest.mark.parametrize('case', ['valid', 'past_coverage', 'missing_duration', 'bool_coverage', 'nonzero_origin'])
def test_opening_grid_keeps_explicit_finite_coverage(case):
    report = {'source': {'sha256': 'a'*64, 'duration_seconds': 20},
              'analysis': {'rhythm': {'status': 'estimated',
                'beats_seconds': [float(value)/2 for value in range(33)],
                'downbeats_seconds': [float(value)*2 for value in range(9)],
                'coverage_seconds': [0., 16.]}}}
    if case == 'past_coverage': report['analysis']['rhythm']['coverage_seconds'][1] = 15.
    if case == 'missing_duration': report['source'].pop('duration_seconds')
    if case == 'bool_coverage': report['analysis']['rhythm']['coverage_seconds'][0] = False
    if case == 'nonzero_origin': report['analysis']['rhythm']['coverage_seconds'][0] = 1.
    result = module().grid_from_report(report, 8000)
    if case == 'valid':
        assert result['status'] == 'estimated' and result['coverage_seconds'] == [0., 16.]
        assert result['downbeat_indices'] == list(range(0, 33, 4))
    else:
        assert result['status'] == 'unsupported'


def published_rhythm_origin(folder, source, payload):
    """Controlled supervisor boundary; real source-clock decode, no ML claim."""
    from djai.audio import native_decoded_timeline, probe
    from djai.cache import atomic_json
    folder.mkdir()
    owner = module()
    identity = digest(source)
    result_path, request_path, status_path = folder/'intro-rhythm.json', folder/'job.json', folder/'job-status.json'
    backend = payload.get('backend', 'beat_this')
    request = {'source': str(source), 'source_sha256': identity, 'destination': str(folder),
               'producer_module': 'djai.intro_rhythm_worker', 'backend': backend}
    atomic_json(request_path, request)
    required = {'intro_rhythm_worker.py', 'models.py', 'audio.py', 'jobs.py', 'intro_preparation.py'}
    if backend == 'allinone_opening': required.update({'structure_model.py', 'structure_features.py'})
    implementations = {str(Path(owner.__file__).with_name(name).resolve()):
                       digest(Path(owner.__file__).with_name(name)) for name in required}
    native = native_decoded_timeline(source, expected_sha256=identity)
    result = dict(payload, producer_module='djai.intro_rhythm_worker', backend=backend,
                  source=dict(probe(source), sha256=identity, duration_seconds=native['source_duration_seconds']),
                  source_timeline=native['source_timeline'], result_path=str(result_path),
                  resources={'peak_process_tree_rss_mib': 512., 'elapsed_seconds': .5},
                  supervision={'cleanup_complete': True, 'containment_mode': 'observed_pid_birth',
                    'unobserved_descendants_excluded': True, 'request_sha256': digest(request_path),
                    'worker_result_sha256_before_supervisor_fields': 'd'*64,
                    'implementation_hashes': implementations})
    atomic_json(result_path, result)
    status = {'status': 'complete', 'source_sha256': identity, 'source_header': probe(source),
              'cleanup_complete': True, 'cleanup_state': 'verified_observed_identities',
              'containment_mode': 'observed_pid_birth', 'unobserved_descendants_excluded': True,
              'observed_process_identities': [{'pid': 123, 'creation_time': 1.}],
              'request_sha256': digest(request_path), 'result_sha256': digest(result_path),
              'worker_result_sha256_before_supervisor_fields': 'd'*64,
              'implementation_hashes': implementations}
    status.update(resources=result['resources'], limits={'memory_mib': 3072, 'timeout_seconds': 600})
    atomic_json(status_path, status)
    return result


def primary_model_control(tmp_path, source, monkeypatch):
    """Current installed-model boundary substitute; no inference/download."""
    import djai.models as models
    folder = tmp_path/'primary-model-control'
    folder.mkdir()
    checkpoint, manifest_path = folder/'small0.ckpt', folder/'manifest.json'
    checkpoint.write_bytes(b'controlled primary model identity')
    manifest = {'sha256': digest(checkpoint), 'name': 'controlled current beat model'}
    manifest_path.write_text(json.dumps(manifest))
    monkeypatch.setattr(models, 'installed_model', lambda: (checkpoint, manifest))
    return {'model': manifest, 'dependencies_sha256': {
        str(source): digest(source), str(checkpoint): digest(checkpoint), str(manifest_path): digest(manifest_path)}}


def test_automatic_independent_fallback_keeps_primary_refusal_and_receipt_hashes(tmp_path, monkeypatch):
    import djai.jobs as jobs
    import djai.structure_model as structure
    source, separation, _, record = packet(tmp_path)
    identity = digest(source)
    manifest = {'sha256': 'b'*64}
    primary = {'status': 'complete', 'source_sha256': identity,
               'source': {'sha256': identity, 'duration_seconds': 32.5},
               'analysis': {'rhythm': {'status': 'unavailable', 'beats_seconds': [], 'downbeats_seconds': []}}}
    primary.update(primary_model_control(tmp_path, source, monkeypatch))
    secondary = {'status': 'complete', 'source_sha256': identity,
                 'source': {'sha256': identity, 'duration_seconds': 32.5},
                 'backend': 'allinone_opening', 'model': manifest,
                 'dependencies_sha256': {str(source): identity, str(separation): digest(separation)},
                 'analysis': {'rhythm': {'status': 'estimated',
                    'beats_seconds': [float(value)/2 for value in range(33)],
                    'downbeats_seconds': [float(value)*2 for value in range(9)],
                    'coverage_seconds': [0., 16.]}}}
    calls = []
    def run(*args, **kwargs):
        calls.append(kwargs)
        value = primary if len(calls) == 1 else secondary
        folder = tmp_path/('primary' if len(calls) == 1 else 'secondary')
        return published_rhythm_origin(folder, source, value)
    monkeypatch.setattr(jobs, 'run_worker', run)
    monkeypatch.setattr(structure, 'installed_structure_model', lambda: manifest)
    owner = module()
    monkeypatch.setattr(owner, '_independent_rhythm_available', lambda: True)
    grid = owner._automatic_rhythm_grid(source, separation, tmp_path, lambda value: value)
    rows = grid['rhythm_evidence']['reports']
    assert grid['status'] == 'estimated' and rows[0]['grid_status'] == 'unsupported'
    assert grid['rhythm_evidence']['selected_report_index'] == 1
    assert rows[0]['sha256'] == digest(rows[0]['result_path'])
    assert calls[1]['parameters']['backend'] == 'allinone_opening'
    assert all(row['memory_mib'] == 3072 and row['timeout_seconds'] == 600 for row in calls)
    deps = {}
    owner._verify_grid_rhythm_evidence(grid, source, sf.info(source), deps)
    assert str(tmp_path/'primary/intro-rhythm.json') in deps and str(tmp_path/'secondary/intro-rhythm.json') in deps
    Path(rows[0]['result_path']).write_text('{}')
    with pytest.raises(ValueError, match='receipt changed'):
        owner._verify_grid_rhythm_evidence(grid, source, sf.info(source), {})


@pytest.mark.parametrize('case', ['source', 'model', 'coverage'])
def test_independent_report_rejects_changed_source_model_or_missing_coverage(tmp_path, monkeypatch, case):
    import djai.structure_model as structure
    source = tmp_path/'source.wav'
    sf.write(source, np.zeros((24000, 2), dtype=np.float32), 8000, subtype='FLOAT')
    identity = digest(source)
    manifest = {'sha256': 'a'*64}
    report = {'status': 'complete', 'source_sha256': identity, 'source': {'sha256': identity},
              'backend': 'allinone_opening', 'model': manifest,
              'dependencies_sha256': {str(source): identity},
              'analysis': {'rhythm': {'coverage_seconds': [0., 90.]}}}
    monkeypatch.setattr(structure, 'installed_structure_model', lambda: manifest)
    if case == 'source': report['source']['sha256'] = '0'*64
    if case == 'model': report['model'] = {'sha256': '0'*64}
    if case == 'coverage': report['analysis']['rhythm'].pop('coverage_seconds')
    if case != 'source': report = published_rhythm_origin(tmp_path/'origin', source, report)
    with pytest.raises(ValueError):
        module()._bound_rhythm_report(report, source)


@pytest.mark.parametrize('case', ['invented_origin', 'partial_origin', 'native_clock', 'implementation', 'model_binding', 'checkpoint_binding'])
def test_rhythm_origin_and_native_clock_are_independently_checked(tmp_path, monkeypatch, case):
    from djai.cache import atomic_json
    source = tmp_path/'source.wav'
    sf.write(source, np.zeros((24000, 2), dtype=np.float32), 8000, subtype='FLOAT')
    payload = {'status': 'complete', 'source_sha256': digest(source),
               'analysis': {'rhythm': {'status': 'estimated'}}}
    payload.update(primary_model_control(tmp_path, source, monkeypatch))
    report = published_rhythm_origin(tmp_path/'origin', source, payload)
    result_path, status_path = Path(report['result_path']), tmp_path/'origin/job-status.json'
    status = json.loads(status_path.read_text())
    if case == 'invented_origin': report.pop('supervision')
    if case == 'partial_origin': status['cleanup_complete'] = False
    if case == 'native_clock': report['source_timeline']['frames'] += 1
    if case == 'implementation':
        path = str(Path(module().__file__).resolve())
        report['supervision']['implementation_hashes'][path] = '0'*64
        status['implementation_hashes'] = report['supervision']['implementation_hashes']
    if case == 'model_binding': report['model'] = {'sha256': '0'*64}
    if case == 'checkpoint_binding': (tmp_path/'primary-model-control/small0.ckpt').write_bytes(b'changed model')
    atomic_json(result_path, report)
    status['result_sha256'] = digest(result_path)
    atomic_json(status_path, status)
    with pytest.raises(ValueError):
        module()._bound_rhythm_report(report, source)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def packet(tmp_path):
    rate, frames = 8000, 260000
    drums = np.zeros((frames, 2), dtype=np.float32)
    # Uneven original groove, never a fabricated beat train in the renderer.
    for bar in range(16):
        for offset in (100, 6100, 10500):
            start = 4000 + bar * 16000 + offset
            if start + 40 < frames:
                drums[start:start+40] = .2
    time = np.arange(frames) / rate
    # Audible periodic stems make loudness checks meaningful; DC fixtures do
    # not exercise a measurable musical passage under the EBU gating policy.
    bass = np.column_stack((.08 * np.sin(2 * np.pi * 80 * time),) * 2).astype(np.float32)
    other_wave = np.column_stack((np.sin(2 * np.pi * 600 * time),) * 2).astype(np.float32)
    other = np.float32(.045) * other_wave
    other[132000:196000] = np.float32(.001) * other_wave[132000:196000]
    vocals = np.zeros_like(drums)
    vocals[10000:17000] = np.column_stack((.025 * np.sin(2 * np.pi * 1000 * time[10000:17000]),) * 2)
    original = drums + bass + other + vocals
    source = tmp_path / 'original.wav'
    sf.write(source, original, rate, subtype='FLOAT')
    stems = []
    for name, audio in [('drums', drums), ('bass', bass), ('other', other), ('vocals', vocals)]:
        path = tmp_path / (name+'.wav')
        sf.write(path, audio, rate, subtype='FLOAT')
        stems.append({'name': name, 'path': str(path), 'sha256': digest(path),
                      'frames': frames, 'channels': 2, 'sample_rate_hz': rate,
                      'time_origin_seconds': 0, 'normalization_applied': False})
    record = {'status': 'complete', 'source_sha256': digest(source),
              'canonical_path': str(source), 'canonical_sha256': digest(source),
              'canonical_frames': frames, 'stems': stems}
    separation = tmp_path/'separation.json'
    separation.write_text(json.dumps(record))
    grid = {'source_sha256': digest(source), 'status': 'estimated',
            'sample_rate_hz': rate, 'beats_per_bar': 4,
            'beat_frames': list(range(4000, 260001, 4000)),
            'downbeat_indices': list(range(0, 65, 4))}
    timing = tmp_path/'grid.json'
    timing.write_text(json.dumps(grid))
    evidence = {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase',
                'source_sha256': digest(source), 'canonical_sha256': digest(source),
                'vocals_sha256': stems[-1]['sha256'], 'sample_rate_hz': rate,
                'frames': frames, 'time_origin_seconds': 0,
                'method': 'Synthetic independent voice and original-script word timing fixture',
                'intervals': [{'start_frame': 10000, 'end_frame': 17000}],
                'transcription': {'method': 'Synthetic timestamp fixture', 'coverage_start_frame': 0,
                                  'coverage_end_frame': frames, 'words': [
                                      {'start_frame': 10000, 'end_frame': 13000, 'text': '\u0645\u0631\u062d\u0628\u0627', 'score': .8},
                                      {'start_frame': 13000, 'end_frame': 17000, 'text': '\u0628\u0643\u0645', 'score': .8}]},
                'dependencies_sha256': {str(source): digest(source),
                                        str(tmp_path/'vocals.wav'): stems[-1]['sha256']}}
    (tmp_path/'vocal-entry.json').write_text(json.dumps(evidence), encoding='utf-8')
    return source, separation, timing, record


def test_real_workflow_writes_eight_bars_and_unchanged_body(tmp_path):
    source, separation, grid, _ = packet(tmp_path)
    before = digest(source)
    destination = tmp_path/'new-output'
    result = module().prepare_from_evidence(source, separation, grid, destination, cue_policy='opening')
    assert result['status'] == 'complete'
    assert result['preparation_status'] == 'prepared_experimental'
    assert result['cue_output_frame'] == 128000
    assert result['cue_source_frame'] == 4000
    assert result['professional_qualified'] is False
    edited, rate = sf.read(result['audio']['full'], dtype='float32', always_2d=True)
    original, _ = sf.read(source, dtype='float32', always_2d=True)
    assert rate == 8000 and len(edited) == 384000
    np.testing.assert_array_equal(edited[128000:], original[4000:])
    assert digest(source) == before
    assert Path(result['audio']['intro']).is_file()
    assert result['selection']['source_start_frame'] == 132000
    assert result['verification']['body_float32_pcm_identity'] is True


@pytest.mark.parametrize('damage', ['wrong_source', 'changed_stem', 'offset_stem', 'normalized_stem', 'wrong_grid'])
def test_mismatched_inputs_cannot_publish_audio(tmp_path, damage):
    source, separation, grid, record = packet(tmp_path)
    if damage == 'wrong_source': record['source_sha256'] = 'a'*64
    if damage == 'changed_stem': Path(record['stems'][0]['path']).write_bytes(b'changed')
    if damage == 'offset_stem': record['stems'][1]['time_origin_seconds'] = .1
    if damage == 'normalized_stem': record['stems'][1]['normalization_applied'] = True
    if damage == 'wrong_grid':
        r=json.loads(grid.read_text());r['source_sha256']='b'*64;grid.write_text(json.dumps(r))
    separation.write_text(json.dumps(record))
    destination = tmp_path/'must-not-publish'
    with pytest.raises(ValueError):
        module().prepare_from_evidence(source, separation, grid, destination, cue_policy='opening')
    assert not list(destination.glob('*.wav'))


def test_missing_downbeats_returns_visible_unsupported_without_audio(tmp_path):
    source, separation, grid, _ = packet(tmp_path)
    r=json.loads(grid.read_text());r.pop('downbeat_indices');grid.write_text(json.dumps(r))
    destination=tmp_path/'unsupported'
    result=module().prepare_from_evidence(source,separation,grid,destination, cue_policy='opening')
    assert result['preparation_status']=='unsupported'
    assert result['professional_qualified'] is False
    assert not list(destination.glob('*.wav'))


def test_grid_adapter_does_not_invent_downbeats(tmp_path):
    source, _, _, _=packet(tmp_path)
    report={'source':{'sha256':digest(source)},'analysis':{'rhythm':{
        'status':'estimated','beats_seconds':[.5+i*.5 for i in range(65)]}}}
    result=module().grid_from_report(report,8000)
    assert result['status']=='unsupported'


def test_grid_adapter_preserves_estimated_downbeat_phase(tmp_path):
    source, _, _, _=packet(tmp_path)
    report={'source':{'sha256':digest(source)},'analysis':{'rhythm':{
        'status':'estimated','beats_seconds':[.5+i*.5 for i in range(65)],
        'downbeats_seconds':[.5+i*2 for i in range(17)]}}}
    result=module().grid_from_report(report,8000)
    assert result['status']=='estimated' and result['beats_per_bar']==4
    assert result['beat_frames'][0]==4000
    assert result['downbeat_indices']==list(range(0,65,4))


def test_public_command_runs_actual_supervised_audio_flow(tmp_path, capsys):
    module()
    from djai.cli import main
    source,separation,grid,_=packet(tmp_path)
    before=digest(source)
    code=main(['prepare-intro',str(source),'--separation',str(separation),
               '--grid',str(grid),'--cue-policy','opening','--output',str(tmp_path/'public-output')])
    assert code==0
    result=json.loads(capsys.readouterr().out)
    assert result['preparation_status']=='prepared_experimental'
    assert result['supervision']['cleanup_complete'] is True
    assert Path(result['audio']['full']).is_file()
    assert digest(source)==before


def test_existing_destination_is_preserved(tmp_path):
    source,separation,grid,_=packet(tmp_path)
    destination=tmp_path/'already-there';destination.mkdir()
    marker=destination/'keep.txt';marker.write_text('retain')
    with pytest.raises(FileExistsError):
        module().prepare_from_evidence(source,separation,grid,destination, cue_policy='opening')
    assert marker.read_text()=='retain'


def test_terminal_input_change_cannot_leave_success_receipt(tmp_path, monkeypatch):
    source,separation,grid,record=packet(tmp_path)
    owner=module();real_verify=owner._verify;calls=0
    def verify(dependencies):
        nonlocal calls
        calls+=1
        if calls==3:
            Path(record['stems'][0]['path']).write_bytes(b'terminal source mutation')
        return real_verify(dependencies)
    monkeypatch.setattr(owner,'_verify',verify)
    destination=tmp_path/'terminal-failure'
    with pytest.raises(ValueError):
        owner.prepare_from_evidence(source,separation,grid,destination, cue_policy='opening')
    receipt=destination/'intro.json'
    assert not receipt.exists() or json.loads(receipt.read_text())['status']!='complete'


@pytest.mark.parametrize('damage',['modified_audio','escaped_audio','changed_input'])
def test_terminal_publication_guard_checks_audio_and_dependencies(tmp_path,damage):
    source,separation,grid,record=packet(tmp_path)
    owner=module();destination=tmp_path/'closure'
    result=owner.prepare_from_evidence(source,separation,grid,destination, cue_policy='opening')
    verify=getattr(owner,'verify_intro_publication',None)
    assert callable(verify),'Missing terminal intro publication verification'
    if damage=='modified_audio': Path(result['audio']['intro']).write_bytes(b'changed export')
    if damage=='escaped_audio': result['audio']['full']=str(source)
    if damage=='changed_input': Path(record['stems'][1]['path']).write_bytes(b'changed input')
    with pytest.raises(ValueError): verify(result,destination,source)


def test_automatic_preflight_checks_both_models_before_separating(tmp_path,monkeypatch):
    import psutil
    from types import SimpleNamespace
    from djai import models,stem_model,separation
    source,_,_,_=packet(tmp_path)
    monkeypatch.setattr(psutil,'virtual_memory',lambda:SimpleNamespace(available=3*1024**3))
    monkeypatch.setattr(models,'installed_model',lambda:None)
    monkeypatch.setattr(stem_model,'installed_stem_model',lambda:(Path('unused'),{}))
    def prohibited(*args,**kwargs): raise AssertionError('Separation ran before rhythm model preflight')
    monkeypatch.setattr(separation,'separate',prohibited)
    with pytest.raises(ValueError,match='rhythm model'):
        module().prepare_intro(source,tmp_path/'no-work')
    assert not (tmp_path/'no-work').exists()

def test_foreign_canonical_cannot_claim_original_body_identity(tmp_path):
    source,separation,grid,record=packet(tmp_path)
    foreign=tmp_path/'foreign.wav'
    sf.write(foreign,np.zeros((record['canonical_frames'],2),dtype=np.float32),8000,subtype='FLOAT')
    record.update(canonical_path=str(foreign),canonical_sha256=digest(foreign))
    separation.write_text(json.dumps(record))
    with pytest.raises(ValueError,match='Canonical PCM does not match'):
        module().prepare_from_evidence(source,separation,grid,tmp_path/'foreign-output')


def test_revocation_replaces_inner_success_without_removing_audio(tmp_path):
    source,separation,grid,_=packet(tmp_path)
    owner=module();destination=tmp_path/'revoke'
    result=owner.prepare_from_evidence(source,separation,grid,destination, cue_policy='opening')
    revoke=getattr(owner,'revoke_intro_publication',None)
    assert callable(revoke),'Missing owned intro revocation'
    revoke(destination,'terminal verification failed')
    assert json.loads((destination/'intro.json').read_text())['status']=='failed'
    assert Path(result['audio']['full']).is_file()


@pytest.mark.parametrize('damage', ['source', 'canonical', 'vocal_stem', 'clock', 'dependency'])
def test_independent_vocal_entry_evidence_cannot_bind_foreign_audio(tmp_path, damage):
    source, separation, grid, _ = packet(tmp_path)
    evidence_path = tmp_path/'vocal-entry.json'
    evidence = json.loads(evidence_path.read_text())
    if damage == 'source': evidence['source_sha256'] = '0'*64
    if damage == 'canonical': evidence['canonical_sha256'] = '1'*64
    if damage == 'vocal_stem': evidence['vocals_sha256'] = '2'*64
    if damage == 'clock': evidence['time_origin_seconds'] = .1
    if damage == 'dependency': evidence['dependencies_sha256'][str(source)] = '3'*64
    evidence_path.write_text(json.dumps(evidence), encoding='utf-8')
    destination = tmp_path/'foreign-voice-output'
    with pytest.raises(ValueError, match='[Vv]ocal-entry'):
        module().prepare_from_evidence(source, separation, grid, destination,
                                       vocal_evidence_path=evidence_path)
    assert not destination.exists()


def test_absent_independent_vocal_entry_is_unsupported_without_audio(tmp_path):
    source, separation, grid, _ = packet(tmp_path)
    destination = tmp_path/'rms-is-not-word-timing'
    result = module().prepare_from_evidence(source, separation, grid, destination)
    assert result['preparation_status'] == 'unsupported'
    assert not list(destination.glob('*.wav'))


@pytest.mark.parametrize('damage', ['changed_export', 'foreign_export', 'changed_source'])
def test_untyped_vocal_entry_receipt_cannot_claim_supervised_exports(tmp_path, damage):
    source, _, _, _ = packet(tmp_path)
    root = tmp_path/'analysis-job'; root.mkdir()
    export = root/'voice.json'; export.write_text('{}')
    result = {'evidence_kind':'corroborated_vocal_phrase', 'status':'estimated',
              'professional_qualified':False, 'source_sha256':digest(source),
              'dependencies_sha256':{str(source):digest(source)},
              'evidence_exports_sha256':{str(export):digest(export)}}
    if damage == 'changed_export': export.write_text('{"changed":true}')
    if damage == 'foreign_export': result['evidence_exports_sha256'] = {str(source):digest(source)}
    if damage == 'changed_source': source.write_bytes(b'changed source')
    with pytest.raises(ValueError):
        module().verify_vocal_entry_evidence_publication(result, root, source)


def level_tone(amplitude, *, seconds=4., rate=8000):
    t = np.arange(round(seconds * rate)) / rate
    tone = (amplitude * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
    return np.column_stack((tone, tone))


def measured_levels(tmp_path, name, pcm, rate=8000):
    # An independent real FFmpeg EBU scanner; no RMS-to-LUFS approximation.
    from djai.quality import loudness
    path = tmp_path / (name + '.wav')
    sf.write(path, pcm, rate, subtype='FLOAT')
    return loudness(path, len(pcm) / rate)


def test_intro_level_match_uses_real_ebu_loudness_without_changing_body(tmp_path):
    api = module()
    base, reference = level_tone(.05), level_tone(.1)
    effect = level_tone(.002)
    effect[:24000] = 0.
    before = [a.copy() for a in (base, effect, reference)]
    matched_base, matched_effect, report = api.match_intro_levels(base, effect, reference, 8000)
    # Scan the unchanged first phrase separately from the final-bar effect.
    intro_levels = measured_levels(tmp_path, 'matched-first-phrase', matched_base[:16000])
    reference_levels = measured_levels(tmp_path, 'reference', reference)
    assert intro_levels['status'] == reference_levels['status'] == 'measured'
    assert abs(intro_levels['integrated_lufs'] - reference_levels['integrated_lufs']) <= .3
    assert matched_base.shape == base.shape and matched_effect.shape == effect.shape
    assert matched_base.dtype == matched_effect.dtype == np.float32
    assert all(np.array_equal(a, b) for a, b in zip(before, (base, effect, reference)))
    # A single scalar must retain relative stem/effect levels and frame locations.
    base_gain = float(matched_base[2, 0] / base[2, 0])
    effect_gain = float(matched_effect[24002, 0] / effect[24002, 0])
    assert base_gain == pytest.approx(effect_gain, rel=1e-6)
    assert np.array_equal(matched_effect[:24000], effect[:24000])
    assert report['status'] == 'matched'
    assert report['requested_gain_db'] == pytest.approx(6.02, abs=.2)
    assert report['applied_gain_db'] == pytest.approx(6.02, abs=.2)
    assert abs(report['matched_reference_delta_lu']) <= .3
    assert report['true_peak_ceiling_dbfs'] == -1.15


@pytest.mark.parametrize('unavailable', ['silent', 'sub_400ms'])
def test_intro_level_match_refuses_unmeasurable_reference(unavailable):
    api = module()
    base = level_tone(.05)
    effect = np.zeros_like(base)
    reference = np.zeros_like(base) if unavailable == 'silent' else level_tone(.1, seconds=.3)
    before = [a.copy() for a in (base, effect, reference)]
    with pytest.raises(ValueError):
        api.match_intro_levels(base, effect, reference, 8000)
    assert all(np.array_equal(a, b) for a, b in zip(before, (base, effect, reference)))


def test_intro_level_match_refuses_infeasible_peak_headroom(tmp_path):
    api = module()
    base = level_tone(.02)
    base[16000] = .95
    effect = np.zeros_like(base)
    reference = level_tone(.2)
    before = [a.copy() for a in (base, effect, reference)]
    # Both inputs are measurable, but equal loudness would raise the isolated
    # transient above the agreed ceiling. Refusal is preferable to hidden clipping.
    assert measured_levels(tmp_path, 'crest-base', base)['status'] == 'measured'
    assert measured_levels(tmp_path, 'crest-reference', reference)['status'] == 'measured'
    with pytest.raises(ValueError):
        api.match_intro_levels(base, effect, reference, 8000)
    assert all(np.array_equal(a, b) for a, b in zip(before, (base, effect, reference)))

def test_handoff_meter_rejects_large_real_loudness_step(tmp_path):
    api=module();rate=8000
    before=level_tone(.025,seconds=4);after=level_tone(.125,seconds=4)
    p=tmp_path/'bad-loudness-step.wav';sf.write(p,np.concatenate((before,after)),rate,subtype='FLOAT')
    checker=getattr(api,'audit_intro_handoff',None)
    assert callable(checker),'Missing continuous handoff-level gate'
    report=checker(p,4*rate)
    assert report['status']=='failed'
    assert report['momentary_delta_lu']>12
    assert report['short_term_delta_lu']>12
    assert report['professional_qualified'] is False


def test_handoff_meter_accepts_small_real_loudness_step(tmp_path):
    api=module();rate=8000
    before=level_tone(.1,seconds=4);after=level_tone(.1*10**(1/20),seconds=4)
    p=tmp_path/'small-loudness-step.wav';sf.write(p,np.concatenate((before,after)),rate,subtype='FLOAT')
    checker=getattr(api,'audit_intro_handoff',None)
    assert callable(checker),'Missing continuous handoff-level gate'
    report=checker(p,4*rate)
    assert report['status']=='passed_engineering_policy'
    assert report['momentary_delta_lu']==pytest.approx(1,abs=.3)
    assert report['short_term_delta_lu']==pytest.approx(1,abs=.3)
    assert report['maximum_boundary_delta_lu']==3.


@pytest.mark.parametrize('times', [(3.9, 8.), (3., 4.5, 7.1)])
def test_handoff_meter_refuses_distant_observations(tmp_path, monkeypatch, times):
    # This tests evidence coverage only; actual FFmpeg loudness steps are tested above.
    from djai import quality
    path = tmp_path / 'sparse-meter.wav'
    sf.write(path, level_tone(.1, seconds=12), 8000, subtype='FLOAT')
    frames = [{'time_seconds': t, 'momentary_lufs': -20.,
               'short_term_lufs': -20.} for t in times]
    monkeypatch.setattr(quality, 'temporal_loudness',
                        lambda *args: {'status': 'measured', 'frames': frames})
    report = module().audit_intro_handoff(path, 4 * 8000)
    assert report['status'] == 'failed'
    assert 'unavailable' in report['reason']


"""Observed-anchor pruning contracts; no fabricated musical bar evidence."""
from copy import deepcopy
from collections import Counter

import pytest

from djai.intro_preparation import grid_from_report


def report_for(positions):
    beats = [.31 + .5 * index for index in range(max(positions) + 9)]
    return {'source': {'sha256': 'c' * 64}, 'analysis': {'rhythm': {
        'status': 'estimated', 'beats_seconds': beats,
        'downbeats_seconds': [beats[index] for index in positions],
    }}}


def assert_fallback_fixture(positions, meter=4):
    intervals = [b - a for a, b in zip(positions, positions[1:])]
    dominant, count = Counter(intervals).most_common(1)[0]
    assert dominant == meter
    assert count / len(intervals) < .8, 'Fixture must exercise the new fallback, not the established branch.'


@pytest.mark.parametrize('phase', [0, 1, 3])
def test_phase_pruning_retains_only_observed_consensus_anchors_and_source_clock(phase):
    retained = [phase + index for index in range(0, 80, 4)]
    rejected = [phase + index for index in (10, 30, 50)]
    observed = sorted(retained + rejected)
    assert_fallback_fixture(observed)
    report = report_for(observed)
    original = deepcopy(report)
    result = grid_from_report(report, 8000)
    assert result['status'] == 'estimated'
    assert result['beats_per_bar'] == 4
    assert result['downbeat_indices'] == retained
    assert set(result['downbeat_indices']).issubset(observed)
    assert result['beat_frames'] == [round(time * 8000) for time in report['analysis']['rhythm']['beats_seconds']]
    assert result['beat_frames'][0] == 2480
    assert result['time_origin_seconds'] == 0
    assert result['source_sha256'] == 'c' * 64
    assert result['meter_qualified'] is False
    pruning = result['phase_pruning']
    assert pruning['retained_indices'] == retained
    assert pruning['rejected_indices'] == rejected
    assert pruning['observed_phase_support_fraction'] == pytest.approx(len(retained) / len(observed))
    assert pruning['policy_support_fraction'] == .8
    assert report == original


def test_exact_eighty_percent_observed_phase_support_is_eligible_without_lowering_policy():
    retained = list(range(0, 80, 4))
    rejected = [2, 18, 34, 50, 66]
    observed = sorted(retained + rejected)
    assert_fallback_fixture(observed)
    result = grid_from_report(report_for(observed), 8000)
    assert result['status'] == 'estimated'
    assert result['downbeat_indices'] == retained
    assert result['phase_pruning']['rejected_indices'] == rejected
    assert result['phase_pruning']['observed_phase_support_fraction'] == .8
    assert result['phase_pruning']['policy_support_fraction'] == .8


def test_observed_phase_support_below_eighty_percent_is_refused():
    observed = sorted(list(range(0, 80, 4)) + [2, 14, 26, 38, 50, 62])
    assert_fallback_fixture(observed)
    assert 20 / len(observed) < .8
    assert grid_from_report(report_for(observed), 8000)['status'] == 'unsupported'


def test_ambiguous_observed_phases_do_not_authorize_choosing_one():
    phase_zero = list(range(0, 40, 4))
    phase_two = list(range(42, 82, 4))
    observed = sorted(phase_zero + phase_two + [9, 17, 25, 51, 59, 67])
    assert_fallback_fixture(observed)
    counts = Counter(index % 4 for index in observed)
    assert max(counts.values()) / len(observed) < .8
    result = grid_from_report(report_for(observed), 8000)
    assert result['status'] == 'unsupported'
    assert 'downbeat_indices' not in result


def test_pruning_without_five_consecutive_regular_observed_anchors_is_refused():
    # Retained spacing support is exactly .8, but neither run reaches five
    # anchors. Missing index12 must never be synthesized to make a four-bar run.
    observed = [0, 2, 4, 8, 16, 20, 24]
    assert_fallback_fixture(observed)
    assert 6 / len(observed) >= .8
    retained = [0, 4, 8, 16, 20, 24]
    assert Counter(b - a for a, b in zip(retained, retained[1:]))[4] / 5 == .8
    result = grid_from_report(report_for(observed), 8000)
    assert result['status'] == 'unsupported'
    assert 'downbeat_indices' not in result


def test_phase_consensus_and_one_regular_run_cannot_override_low_retained_spacing_support():
    observed = [0, 4, 8, 12, 16, 20, 28, 36, 44, 52]
    assert_fallback_fixture(observed)
    assert len({index % 4 for index in observed}) == 1
    assert observed[:5] == [0, 4, 8, 12, 16]
    # Agreement on phase alone does not supply the many missing observed bars.
    assert grid_from_report(report_for(observed), 8000)['status'] == 'unsupported'


def test_existing_supported_adapter_branch_keeps_every_observed_anchor_without_pruning():
    observed = list(range(0, 65, 4))
    report = report_for(observed)
    result = grid_from_report(report, 8000)
    assert result['status'] == 'estimated'
    assert result['downbeat_indices'] == observed
    assert result['method'] == 'dominant spacing between estimated downbeats on the reported beat grid'
    assert 'phase_pruning' not in result
    assert result['beat_frames'] == [round(time * 8000) for time in report['analysis']['rhythm']['beats_seconds']]


def test_existing_supported_branch_does_not_acquire_fallback_contiguous_run_requirement():
    # The requested repair is a fallback; established .8 spacing behavior stays
    # unchanged even when it would not satisfy the fallback's new run condition.
    observed = [0, 4, 8, 16, 20, 24]
    result = grid_from_report(report_for(observed), 8000)
    assert result['status'] == 'estimated'
    assert result['downbeat_indices'] == observed
    assert 'phase_pruning' not in result


def test_prefix_level_review_repairs_real_quiet_preroll_dip_with_bounded_late_fade(tmp_path):
    from djai.intro_audio import assemble_prefix
    api = module()
    base = level_tone(.1, seconds=8)
    effect = np.zeros_like(base)
    preroll = level_tone(.005, seconds=2)
    reference = level_tone(.1, seconds=4)
    originals = [value.copy() for value in (base, effect, preroll, reference)]
    baseline, _ = assemble_prefix(base, effect, preroll, 6 * 8000)
    path = tmp_path / 'quiet-preroll-baseline.wav'
    sf.write(path, np.concatenate((baseline, reference)), 8000, subtype='FLOAT')
    failed = api.audit_intro_handoff(path, len(baseline))
    assert failed['status'] == 'failed'
    assert failed['momentary_delta_lu'] > 3
    helper = getattr(api, 'prepare_prefix_with_level_review', None)
    assert callable(helper), 'Missing bounded rendered-prefix level review.'
    prefix, junction = helper(base, effect, preroll, 8000, 6 * 8000, 4, reference)
    assert prefix.shape == base.shape and prefix.dtype == np.float32
    assert np.array_equal(prefix[:6 * 8000], base[:6 * 8000])
    review = junction['level_review']
    assert review['status'] == 'passed_engineering_policy'
    assert review['accepted_base_fade_frames'] in (4000, 2000)
    assert 2 <= len(review['attempts']) <= 3
    edited = tmp_path / 'quiet-preroll-reviewed.wav'
    sf.write(edited, np.concatenate((prefix, reference)), 8000, subtype='FLOAT')
    fresh = api.audit_intro_handoff(edited, len(prefix))
    assert fresh['status'] == 'passed_engineering_policy'
    assert abs(fresh['momentary_delta_lu']) <= 3
    assert abs(fresh['short_term_delta_lu']) <= 3
    assert fresh['meter']['summary']['true_peak_dbfs'] <= -1.1
    assert all(np.array_equal(old, value) for old, value in zip(originals, (base, effect, preroll, reference)))


def test_prefix_level_review_can_use_quarter_beat_lift_for_a_quieter_tail(tmp_path):
    api = module()
    base = level_tone(.1, seconds=8)
    base[-8000:] *= np.float32(.55)
    effect = np.zeros_like(base)
    preroll = level_tone(.005, seconds=2)
    reference = level_tone(.1, seconds=4)
    originals = [value.copy() for value in (base, effect, preroll, reference)]
    prefix, junction = api.prepare_prefix_with_level_review(base, effect, preroll, 8000,
                                                            48000, 4, reference)
    review = junction['level_review']
    assert review['accepted_base_fade_frames'] == 1000
    assert 0 < review['accepted_final_beat_gain_db'] <= 3
    assert len(review['attempts']) <= 9
    path = tmp_path/'quarter-beat-handoff.wav'
    sf.write(path, np.concatenate((prefix, reference)), 8000, subtype='FLOAT')
    actual = api.audit_intro_handoff(path, len(prefix))
    assert actual['status'] == 'passed_engineering_policy'
    assert abs(actual['momentary_delta_lu']) <= 3
    assert abs(actual['short_term_delta_lu']) <= 3
    assert actual['meter']['summary']['true_peak_dbfs'] <= -1.1
    assert all(np.array_equal(old, value) for old, value in zip(originals, (base, effect, preroll, reference)))


def test_prefix_level_review_keeps_original_full_bar_candidate_pcm_when_it_passes():
    from djai.intro_audio import assemble_prefix
    api = module()
    base = level_tone(.1, seconds=8)
    effect = np.zeros_like(base)
    fade = np.cos(np.linspace(0, np.pi / 2, 16000))[:, None]
    preroll = (level_tone(.1, seconds=2).astype(np.float64) * (1 - fade)).astype(np.float32)
    reference = level_tone(.1, seconds=4)
    expected, _ = assemble_prefix(base, effect, preroll, 6 * 8000)
    helper = getattr(api, 'prepare_prefix_with_level_review', None)
    assert callable(helper), 'Missing bounded rendered-prefix level review.'
    prefix, junction = helper(base, effect, preroll, 8000, 6 * 8000, 4, reference)
    assert np.array_equal(prefix, expected)
    assert junction['level_review']['status'] == 'passed_engineering_policy'
    assert junction['level_review']['accepted_base_fade_frames'] == 16000
    assert len(junction['level_review']['attempts']) == 1


def test_prefix_level_review_refuses_all_candidates_without_changing_source_inputs():
    api = module()
    base = level_tone(.0001, seconds=8)
    effect = np.zeros_like(base)
    preroll = level_tone(.0001, seconds=2)
    reference = level_tone(.1, seconds=4)
    originals = [value.copy() for value in (base, effect, preroll, reference)]
    helper = getattr(api, 'prepare_prefix_with_level_review', None)
    assert callable(helper), 'Missing bounded rendered-prefix level review.'
    with pytest.raises(ValueError):
        helper(base, effect, preroll, 8000, 6 * 8000, 4, reference)
    assert all(np.array_equal(old, value) for old, value in zip(originals, (base, effect, preroll, reference)))


def test_prefix_level_review_uses_bounded_final_beat_lift_for_naturally_quieter_donor_tail(tmp_path):
    from djai.intro_audio import assemble_prefix
    api = module()
    rate = 8000
    base = level_tone(.1, seconds=8)
    base[-rate:] *= np.float32(.7)
    effect = np.zeros_like(base)
    preroll = level_tone(.005, seconds=2)
    reference = level_tone(.1, seconds=4)
    originals = [value.copy() for value in (base, effect, preroll, reference)]
    # Each unlifted timing alternative must independently fail the unchanged
    # local level rule. The remedy cannot be a relaxed acceptance threshold.
    for fade_frames in (16000, 4000, 2000):
        unlifted, _ = assemble_prefix(base, effect, preroll, 6 * rate,
                                      base_fade_frames=fade_frames)
        path = tmp_path / ('unlifted-' + str(fade_frames) + '.wav')
        sf.write(path, np.concatenate((unlifted, reference)), rate, subtype='FLOAT')
        report = api.audit_intro_handoff(path, len(unlifted))
        assert report['status'] == 'failed'
        assert report['momentary_delta_lu'] > 3
        assert report['meter']['summary']['true_peak_dbfs'] <= -1.1

    prefix, junction = api.prepare_prefix_with_level_review(base, effect, preroll, rate,
                                                            6 * rate, 4, reference)
    review = junction['level_review']
    assert review['status'] == 'passed_engineering_policy'
    assert 0 < review['accepted_final_beat_gain_db'] <= 3
    assert 4 <= len(review['attempts']) <= 9
    unlifted, _ = assemble_prefix(base, effect, preroll, 6 * rate,
                                  base_fade_frames=review['accepted_base_fade_frames'])
    assert np.array_equal(prefix[:len(base) - 4000], unlifted[:len(base) - 4000])
    assert prefix.shape == base.shape and prefix.dtype == np.float32
    path = tmp_path / 'bounded-final-beat-lift.wav'
    sf.write(path, np.concatenate((prefix, reference)), rate, subtype='FLOAT')
    fresh = api.audit_intro_handoff(path, len(prefix))
    assert fresh['status'] == 'passed_engineering_policy'
    assert abs(fresh['momentary_delta_lu']) <= 3
    assert abs(fresh['short_term_delta_lu']) <= 3
    assert fresh['meter']['summary']['true_peak_dbfs'] <= -1.1
    assert all(np.array_equal(old, value) for old, value in zip(originals, (base, effect, preroll, reference)))


def typed_vocal_reports(tmp_path, monkeypatch):
    """Diagnostic report validator fixture; no inference/expert qualification."""
    from djai.audio import decode_file
    from djai.cache import atomic_json
    from djai.intro_worker import voice_intervals
    from djai import intro_worker
    from djai.lyrics_worker import inspect_decoded_segments
    source, _, _, record = packet(tmp_path)
    root = tmp_path/'typed-analysis'; root.mkdir()
    voice_pcm, word_pcm = root/'voice-canonical.wav', root/'word-canonical.wav'
    decode_file(source, voice_pcm, sample_rate=22050, channels=1)
    decode_file(source, word_pcm, sample_rate=16000, channels=1)
    models = {'voice': {'name':'synthetic-voice-validator-fixture'},
              'words': {'name':'synthetic-word-validator-fixture'}}
    monkeypatch.setattr(intro_worker, 'installed_vocal_entry_models',
                        lambda: (models['voice'], models['words'], None, None, 'synthetic-int8'))
    from djai.audio import native_decoded_timeline
    timeline = native_decoded_timeline(source, expected_sha256=digest(source))['source_timeline']
    count = 1 + sf.info(voice_pcm).frames//315
    scores = [.1]*count
    for index in range(88, 149): scores[index] = .9
    voice = {'status':'complete', 'evidence_kind':'dedicated_voice_activity',
             'source_sha256':digest(source), 'source_timeline':timeline,
             'model':models['voice'], 'frame_count':count,
             'frame_centers_seconds':[index/70 for index in range(count)],
             'author_smoothed_scores':scores,
             'configuration':{'diagnostic_threshold':.51,'comparison':'strictly_greater'},
             'canonical':{'path':str(voice_pcm),'sha256':digest(voice_pcm),
                          'frames':sf.info(voice_pcm).frames,'sample_rate_hz':22050,'channels':1}}
    raw = [{'start':1.25, 'end':2.125, 'text':'مرحبا بكم', 'avg_logprob':-.2,
            'no_speech_prob':.1, 'words':[
                {'start':1.25,'end':1.625,'word':'مرحبا','probability':.8},
                {'start':1.625,'end':2.125,'word':'بكم','probability':.8}]}]
    accepted, _ = inspect_decoded_segments(raw, 0, 30)
    words = {'status':'complete','evidence_kind':'word_timing',
             'source_sha256':digest(source),'source_timeline':timeline,'time_origin_seconds':0,
             'backend':'synthetic-int8','model':models['words'],'coverage_seconds':32.5,
             'canonical':{'path':str(word_pcm),'sha256':digest(word_pcm),
                          'frames':sf.info(word_pcm).frames,'sample_rate_hz':16000,'channels':1},
             'configuration':{'window_seconds':30,'maximum_coverage_seconds':120,
                              'task':'transcribe','word_timestamps':True,'temperature':0,
                              'beam_size':3,'condition_on_previous_text':False,'vad_filter':False,
                              'prompt':None,'device':'cpu','compute_type':'int8'},
             'windows':[{'start_seconds':0.,'end_seconds':30.,'decoded_segments':raw,
                         'segments':accepted,'detected_language':{'code':'ar'}},
                        {'start_seconds':30.,'end_seconds':32.5,'decoded_segments':[],
                         'segments':[],'detected_language':{'code':'ar'}}]}
    voice_path, word_path = root/'voice.json', root/'words.json'
    atomic_json(voice_path, voice); atomic_json(word_path, words)
    result = json.loads((tmp_path/'vocal-entry.json').read_text())
    result.update(professional_qualified=False, lead_vocal_identification_qualified=False,
                  models=models, reports={'voice':{'path':str(voice_path),'sha256':digest(voice_path)},
                                          'words':{'path':str(word_path),'sha256':digest(word_path)}},
                  evidence_exports_sha256={str(p):digest(p) for p in (voice_pcm,word_pcm,voice_path,word_path)},
                  intervals=voice_intervals(voice,8000,260000,260000))
    result['transcription']['words'] = [dict(row,language='ar',segment_text='مرحبا بكم')
                                       for row in result['transcription']['words']]
    from djai.intro_selection import lexical_word_projection
    result['transcription']['lexical_projection'] = lexical_word_projection(result['transcription']['words'])
    return source, root, result, voice_path, word_path


def test_typed_diagnostic_reports_rederive_words_without_claiming_model_qualification(tmp_path, monkeypatch):
    source, root, result, _, _ = typed_vocal_reports(tmp_path, monkeypatch)
    module().verify_vocal_entry_evidence_publication(result, root, source)
    assert result['professional_qualified'] is False
    assert result['lead_vocal_identification_qualified'] is False


def test_older_caption_normalizer_replays_only_identical_word_projection(tmp_path, monkeypatch):
    source, root, result, _, _ = typed_vocal_reports(tmp_path, monkeypatch)
    projection = result['transcription']['lexical_projection']
    projection['policy']['normalization'] = 'NFKC casefold, combining-mark removal, boundary punctuation stripping'
    original = json.dumps(result, ensure_ascii=False)
    module().verify_vocal_entry_evidence_publication(result, root, source)
    assert json.dumps(result, ensure_ascii=False) == original


@pytest.mark.parametrize('damage', ['unknown_policy', 'changed_words'])
def test_caption_policy_replay_cannot_change_any_classification(tmp_path, monkeypatch, damage):
    source, root, result, _, _ = typed_vocal_reports(tmp_path, monkeypatch)
    # A saved JSON report has separate word objects in each field. Preserve
    # that boundary so this control alters only the stored caption projection.
    projection = json.loads(json.dumps(result['transcription']['lexical_projection']))
    result['transcription']['lexical_projection'] = projection
    projection['policy']['normalization'] = 'NFKC casefold, combining-mark removal, boundary punctuation stripping'
    if damage == 'unknown_policy':
        projection['policy']['normalization'] = 'arbitrary replacement policy'
    else:
        projection['words'][0]['text'] = 'replacement'
    with pytest.raises(ValueError, match='caption exclusions'):
        module().verify_vocal_entry_evidence_publication(result, root, source)


@pytest.mark.parametrize('damage', ['invented_word','altered_score','invented_voice_interval',
                                    'missing_canonical','wrong_model','wrong_native_origin',
                                    'altered_accepted_projection','foreign_canonical_pcm'])
def test_typed_vocal_reports_cannot_substitute_unbound_projection(tmp_path, monkeypatch, damage):
    from djai.cache import atomic_json
    source, root, result, voice_path, word_path = typed_vocal_reports(tmp_path, monkeypatch)
    if damage == 'invented_word': result['transcription']['words'][0]['text'] = 'invented'
    if damage == 'altered_score': result['transcription']['words'][0]['score'] = 1.
    if damage == 'invented_voice_interval': result['intervals'][0]['start_frame'] += 1
    if damage == 'missing_canonical': result['evidence_exports_sha256'].pop(str(root/'voice-canonical.wav'))
    if damage == 'wrong_model': result['models']['voice'] = {'name':'other'}
    if damage in ('wrong_native_origin','altered_accepted_projection','foreign_canonical_pcm'):
        report = json.loads(word_path.read_text())
        if damage == 'wrong_native_origin': report['time_origin_seconds'] = .2
        if damage == 'altered_accepted_projection': report['windows'][0]['segments'][0]['words'][0]['text'] = 'changed'
        if damage == 'foreign_canonical_pcm':
            path = Path(report['canonical']['path'])
            sf.write(path, np.zeros((sf.info(path).frames,1), dtype=np.float32),16000,subtype='FLOAT')
            report['canonical']['sha256'] = digest(path)
            result['evidence_exports_sha256'][str(path)] = digest(path)
        atomic_json(word_path, report)
        result['reports']['words']['sha256'] = digest(word_path)
        result['evidence_exports_sha256'][str(word_path)] = digest(word_path)
    with pytest.raises(ValueError):
        module().verify_vocal_entry_evidence_publication(result, root, source)


def ranked_donor_fixture(tmp_path):
    from djai.intro_selection import select_intro
    source, _, grid, record = packet(tmp_path)
    stems = {row['name']:Path(row['path']) for row in record['stems']}
    selection = select_intro(stems,json.loads(grid.read_text()),cue_policy='opening')
    assert len(selection['candidates']) == 3
    dependencies = {str(source):digest(source), **{str(path):digest(path) for path in stems.values()}}
    return source, stems, selection, sf.info(source), dependencies


def test_ranked_donor_retries_measured_headroom_and_keeps_actual_failed_meters(tmp_path, monkeypatch):
    api = module()
    source, stems, selection, info, dependencies = ranked_donor_fixture(tmp_path)
    actual_make = api.make_intro
    calls = []
    def donor_with_initial_peak_failures(*args, **kwargs):
        base, effect, construction = actual_make(*args, **kwargs)
        calls.append(1)
        if len(calls) <= 2:
            base = base.copy()
            base[0] = base[len(base)//2] = .99
        return base, effect, construction
    monkeypatch.setattr(api,'make_intro',donor_with_initial_peak_failures)
    selected, base, effect, construction, reference = api._prepare_ranked_donor(
        stems, selection, source, info, dependencies)
    assert len(calls) == 3
    assert selected['selected_candidate_ordinal'] == 2
    assert selected['source_start_frame'] == selection['candidates'][2]['source_start_frame']
    assert selected['cue_source_frame'] == selection['cue_source_frame']
    review = construction['candidate_level_review']
    assert [row['status'] for row in review['attempts']] == [
        'unsupported_headroom','unsupported_headroom','passed_level_and_headroom_policy']
    for ordinal in (0,1):
        row = review['attempts'][ordinal]
        assert row['source_candidate'] == selection['candidates'][ordinal]
        meters = row['level_evidence']
        assert meters['raw_full_intro']['true_peak_dbfs'] + meters['requested_gain_db'] > -1.15
    assert construction['level_matching']['combined_intro_effect']['true_peak_dbfs'] <= -1.1
    assert abs(construction['level_matching']['matched_reference_delta_lu']) <= .3
    assert np.isfinite(base+effect).all() and len(reference) > 0
    assert digest(source) == dependencies[str(source)]


def test_ranked_donor_does_not_retry_invalid_evidence_errors(tmp_path, monkeypatch):
    api = module()
    source, stems, selection, info, dependencies = ranked_donor_fixture(tmp_path)
    calls = []
    def corrupt_meter(*args):
        calls.append(1)
        raise ValueError('Source/intro loudness or true peak is unavailable.')
    monkeypatch.setattr(api,'match_intro_levels',corrupt_meter)
    with pytest.raises(ValueError,match='unavailable'):
        api._prepare_ranked_donor(stems,selection,source,info,dependencies)
    assert len(calls) == 1


def test_ranked_donor_refuses_when_all_three_measured_peaks_fail(tmp_path, monkeypatch):
    api = module()
    source, stems, selection, info, dependencies = ranked_donor_fixture(tmp_path)
    actual_make = api.make_intro
    def peaky_donor(*args, **kwargs):
        base, effect, construction = actual_make(*args, **kwargs)
        base = base.copy(); base[0] = base[len(base)//2] = .99
        return base, effect, construction
    monkeypatch.setattr(api,'make_intro',peaky_donor)
    with pytest.raises(api.IntroHeadroomError,match='No admitted donor') as caught:
        api._prepare_ranked_donor(stems,selection,source,info,dependencies)
    attempts = caught.value.evidence['attempts']
    assert len(attempts) == 3
    assert all(row['status'] == 'unsupported_headroom' for row in attempts)
    assert all(row['level_evidence']['raw_full_intro']['true_peak_dbfs'] +
               row['level_evidence']['requested_gain_db'] > -1.15 for row in attempts)


# Versioned public final-peak policy. These controls exercise actual PCM and meters;
# synthetic fixtures establish engineering behavior, not musical acceptance.
def _final_peak_packet(tmp_path, hot):
    source, separation, grid, record = packet(tmp_path)
    if hot:
        pcm, rate = sf.read(source, dtype='float32', always_2d=True)
        # A late isolated crest must participate in whole-file gain selection.
        pcm[-4000:-3990] = [.95, -.93]
        sf.write(source, pcm, rate, subtype='FLOAT')
        identity = digest(source)
        record.update(source_sha256=identity, canonical_sha256=identity)
        separation.write_text(json.dumps(record))
        timing = json.loads(grid.read_text()); timing['source_sha256'] = identity
        grid.write_text(json.dumps(timing))
    return source, separation, grid


@pytest.mark.parametrize('hot', [False, True])
def test_final_peak_policy_one_gain_full_prefix_preview_and_body(tmp_path, monkeypatch, hot):
    from djai import quality
    api = module()
    source, separation, grid = _final_peak_packet(tmp_path, hot)
    original_bytes = source.read_bytes()
    captured = {}
    actual = quality.master_peak_copy
    def observe_assembly(path, folder, **kwargs):
        captured['pcm'], captured['rate'] = sf.read(path, dtype='float32', always_2d=True)
        return actual(path, folder, **kwargs)
    monkeypatch.setattr(quality, 'master_peak_copy', observe_assembly)
    result = api.prepare_from_evidence(source, separation, grid, tmp_path/'final',
                                      cue_policy='opening', headroom_policy='final_peak_minus3_v1')
    gain = result['verification']['body_gain_linear']
    assert 0 < gain <= 1 and (gain < 1 if hot else gain == 1)
    full, rate = sf.read(result['audio']['full'], dtype='float32', always_2d=True)
    intro, _ = sf.read(result['audio']['intro'], dtype='float32', always_2d=True)
    preview, _ = sf.read(result['audio']['preview'], dtype='float32', always_2d=True)
    np.testing.assert_array_equal(full, (captured['pcm'].astype(np.float64)*gain).astype(np.float32))
    np.testing.assert_array_equal(intro, full[:result['cue_output_frame']])
    np.testing.assert_array_equal(preview, full[:min(len(full), rate*60)])
    original, _ = sf.read(source, dtype='float32', always_2d=True)
    np.testing.assert_array_equal(full[result['cue_output_frame']:],
                                 (original[result['cue_source_frame']:].astype(np.float64)*gain).astype(np.float32))
    assert result['cue_source_frame'] == 4000 and result['cue_output_frame'] == 128000
    assert rate == captured['rate'] == 8000 and len(full) == 384000
    assert source.read_bytes() == original_bytes
    assert result['verification']['body_uniform_gain_equivalence'] is True
    assert result['verification']['inserted_gap_frames'] == 0
    assert result['final_peak']['same_selected_gain_for_all_outputs'] is True
    assert result['final_peak']['mastering']['limiting_or_compression'] is False
    for name, row in result['final_peak']['released_peaks'].items():
        assert row['true_peak_dbfs'] <= -3 and row['sample_peak_linear'] <= 10**(-3/20)
        assert row['sha256'] == result['output_sha256'][name]
    api.verify_intro_publication(result, tmp_path/'final', source)
    assert not list((tmp_path/'final').glob('.intro-peak-*'))


def test_final_peak_optional_mp3_overshoot_selects_common_gain_from_original(tmp_path, monkeypatch):
    from djai import quality
    source, separation, grid = _final_peak_packet(tmp_path, True)
    actual = quality.loudness
    encoded = []
    def overshoot_once(path, duration):
        report = actual(path, duration)
        if Path(path).suffix == '.mp3':
            encoded.append(report['true_peak_dbfs'])
            if len(encoded) == 1:
                return dict(report, true_peak_dbfs=-2.5)
        return report
    monkeypatch.setattr(quality, 'loudness', overshoot_once)
    result = module().prepare_from_evidence(source, separation, grid, tmp_path/'final',
                    cue_policy='opening', headroom_policy='final_peak_minus3_v1', export_mp3=True)
    master = result['final_peak']['mastering']
    assert len(master['attempts']) == 2
    assert master['attempts'][1]['gain_linear'] < master['attempts'][0]['gain_linear']
    assert result['verification']['body_gain_linear'] == master['applied_gain_linear']
    assert result['verification']['body_uniform_gain_equivalence'] is True
    assert set(result['final_peak']['released_peaks']) == {'prepared-song.wav','intro.wav','preview.wav','prepared-song.mp3'}
    module().verify_intro_publication(result, tmp_path/'final', source)


@pytest.mark.parametrize('fault', ['unavailable', 'overshoot'])
def test_final_peak_derivative_meter_refusal_cannot_publish_success(tmp_path, monkeypatch, fault):
    from djai import quality
    source, separation, grid = _final_peak_packet(tmp_path, False)
    actual = quality.loudness
    def damage_final_intro(path, duration):
        report = actual(path, duration)
        if Path(path).name == 'intro.wav':
            return dict(report, true_peak_dbfs=None if fault == 'unavailable' else -2.9)
        return report
    monkeypatch.setattr(quality, 'loudness', damage_final_intro)
    with pytest.raises(ValueError):
        module().prepare_from_evidence(source, separation, grid, tmp_path/'failed',
                         cue_policy='opening', headroom_policy='final_peak_minus3_v1')
    receipt = json.loads((tmp_path/'failed/intro.json').read_text())
    assert receipt['status'] == 'failed' and receipt['published'] is False
    assert 'audio' not in receipt
    assert not list((tmp_path/'failed').glob('.intro-peak-*'))


def test_public_default_is_final_peak_and_explicit_historical_policies_survive(tmp_path, monkeypatch):
    from djai import jobs
    source, separation, grid = _final_peak_packet(tmp_path, False)
    calls = []
    def inspect_job(*args, **kwargs):
        calls.append(kwargs); return {'status':'captured_software_job'}
    monkeypatch.setattr(jobs, 'run_worker', inspect_job)
    api = module()
    api.prepare_intro(source, tmp_path/'public', separation_path=separation, grid_path=grid, cue_policy='opening')
    assert calls[-1]['parameters']['headroom_policy'] == 'final_peak_minus3_v1'
    assert calls[-1]['memory_mib'] == 512 and 0 < calls[-1]['timeout_seconds'] <= 600
    api.prepare_intro(source, tmp_path/'old', separation_path=separation, grid_path=grid,
                      cue_policy='opening', headroom_policy='preserve_source_pcm')
    assert 'headroom_policy' not in calls[-1]['parameters']
    api.prepare_intro(source, tmp_path/'old-uniform', separation_path=separation, grid_path=grid,
                      cue_policy='opening', headroom_policy='uniform_output_gain')
    assert calls[-1]['parameters']['headroom_policy'] == 'uniform_output_gain'
    with pytest.raises(ValueError, match='MP3 export'):
        api.prepare_intro(source, tmp_path/'invalid', separation_path=separation, grid_path=grid,
                          cue_policy='opening', headroom_policy='preserve_source_pcm', export_mp3=True)
