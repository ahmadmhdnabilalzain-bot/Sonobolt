"""Independent policy controls; cloud execution only, no listening claims."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


D = load('generic_saved_stem_controls', Path(__file__).with_name('runner.py'))
SHA = 'a'*64


def rhythm_fixture(*, meter=4, bars=12, rate=8000, beat_frames=2000):
    beats = list(range(0, bars*meter*beat_frames+1, beat_frames))
    report = dict(status='complete', source_sha256=SHA, analysis=dict(rhythm=dict(
        status='estimated', method='synthetic_observed_clock_control',
        beats_seconds=[x/rate for x in beats],
        downbeats_seconds=[x/rate for x in beats[::meter]])))
    frames = beats[-1]+beat_frames
    return report, frames


def grid_fixture(*, meter=4, bars=12, rate=8000, beat_frames=2000):
    report, frames = rhythm_fixture(meter=meter, bars=bars, rate=rate, beat_frames=beat_frames)
    return D.grid_from_rhythm(report, SHA, frames, rate), frames


def test_grid_is_bound_to_original_source_and_observed_meter_without_uniform_retiming():
    for meter in (3, 4, 6):
        report, frames = rhythm_fixture(meter=meter)
        grid = D.grid_from_rhythm(report, SHA, frames, 8000)
        assert grid['beats_per_bar'] == meter
        assert grid['source_sha256'] == SHA and grid['professional_qualified'] is False
        assert grid['downbeat_frames'] == grid['beat_frames'][::meter]
    report, frames = rhythm_fixture()
    # Nonuniform observed intervals stay nonuniform; no global BPM extrapolation.
    beats = report['analysis']['rhythm']['beats_seconds']
    beats[9] += .01
    grid = D.grid_from_rhythm(report, SHA, frames, 8000)
    assert grid['beat_frames'][9] == round(beats[9]*8000)
    assert len(set(np.diff(grid['beat_frames']).tolist())) > 1
    with pytest.raises(ValueError, match='rhythm_source_binding_invalid'):
        D.grid_from_rhythm(report, 'b'*64, frames, 8000)


def test_grid_refuses_boolean_nonfinite_unordered_outside_and_native_collision_events():
    report, frames = rhythm_fixture()
    for replacement in (True, float('nan'), float('inf'), -1., frames/8000+1.):
        bad = json.loads(json.dumps(report))
        bad['analysis']['rhythm']['beats_seconds'][2] = replacement
        with pytest.raises(ValueError, match='rhythm_events_invalid'):
            D.grid_from_rhythm(bad, SHA, frames, 8000)
    duplicate = json.loads(json.dumps(report))
    duplicate['analysis']['rhythm']['beats_seconds'][2] = .25
    with pytest.raises(ValueError, match='rhythm_events_invalid'):
        D.grid_from_rhythm(duplicate, SHA, frames, 8000)
    collision = json.loads(json.dumps(report))
    collision['analysis']['rhythm']['beats_seconds'][1] = 1e-9
    with pytest.raises(ValueError, match='rhythm_native_event_collision'):
        D.grid_from_rhythm(collision, SHA, frames, 8000)


def test_grid_requires_downbeats_on_observed_beats_and_supported_consistent_meter():
    report, frames = rhythm_fixture()
    bad = json.loads(json.dumps(report))
    bad['analysis']['rhythm']['downbeats_seconds'][2] += .01
    with pytest.raises(ValueError, match='downbeat_not_observed_on_beat'):
        D.grid_from_rhythm(bad, SHA, frames, 8000)
    unsupported, count = rhythm_fixture(meter=5)
    with pytest.raises(ValueError, match='unsupported_or_inconsistent_observed_meter'):
        D.grid_from_rhythm(unsupported, SHA, count, 8000)
    short, count = rhythm_fixture(bars=7)
    with pytest.raises(ValueError, match='unsupported_or_inconsistent_observed_meter'):
        D.grid_from_rhythm(short, SHA, count, 8000)


def test_vocal_cue_uses_first_sustained_run_and_an_observed_bar_with_pickup():
    grid, frames = grid_fixture(beat_frames=2000)
    bar = 8000
    vocals = np.zeros((frames, 2), np.float32)
    vocals[3*bar:7*bar] = .0625
    cue = D.select_vocal_cue(vocals, grid, 8000)
    assert cue['cue_source_frame'] == cue['onset_frame'] == 3*bar
    assert cue['previous_bar_frame'] == 2*bar and cue['pickup_frames'] == 0
    assert cue['word_onset_verified'] is False and cue['status'] == 'estimated'
    vocals[:]=0
    vocals[3*bar+4000:8*bar] = .0625
    pickup = D.select_vocal_cue(vocals, grid, 8000)
    assert pickup['onset_frame'] == 3*bar+4000
    assert pickup['cue_source_frame'] == 4*bar and pickup['previous_bar_frame'] == 3*bar
    assert pickup['pickup_frames'] == 4000 and pickup['one_bar_pickup_available'] is True
    assert pickup['cue_source_frame'] in grid['downbeat_frames']


def test_short_vocal_tag_silence_and_low_noise_cannot_be_sustained_cue():
    grid, frames = grid_fixture()
    silence = np.zeros((frames, 2), np.float32)
    for value in (silence, np.full_like(silence, 1e-5)):
        with pytest.raises(ValueError, match='no_supported_sustained_vocal_activity'):
            D.select_vocal_cue(value, grid, 8000)
    tag = silence.copy()
    tag[24000:30400] = .0625  # .8-second isolated effect/tag, not a sustained passage.
    with pytest.raises(ValueError, match='no_four_bar_sustained_vocal_cue'):
        D.select_vocal_cue(tag, grid, 8000)


def test_donor_prefers_coherent_eight_bar_drums_and_same_interval_other():
    grid, frames = grid_fixture(bars=8)
    drums = np.full((frames, 2), .125, np.float32)
    other = np.zeros_like(drums)
    before = (drums.tobytes(), other.tobytes())
    donor = D.select_donor(drums, other, grid, 8000)
    assert donor['source_start_frame'] == 0 and donor['source_end_frame'] == 64000
    assert donor['bar_offsets_frames'] == list(range(0, 64001, 8000))
    assert donor['repeat'] == 1 and donor['eight_bar_rhythm_repeat_cosine_minimum'] >= .85
    assert donor['vocal_absence_established'] is False
    assert before == (drums.tobytes(), other.tobytes())


def test_changing_eight_bar_melody_falls_back_to_four_bar_phrase_repeated_twice():
    grid, frames = grid_fixture(bars=8)
    drums = np.full((frames, 2), .125, np.float32)
    time = np.arange(frames)/8000
    melody = .025*np.sin(2*np.pi*np.where(np.arange(frames)<32000, 220., 880.)*time)
    other = np.column_stack((melody, melody)).astype(np.float32)
    donor = D.select_donor(drums, other, grid, 8000)
    assert donor['repeat'] == 2 and len(donor['bar_offsets_frames']) == 5
    assert donor['source_end_frame']-donor['source_start_frame'] == 32000
    assert donor['eight_bar_other_spectrum_repeat_cosine'] is None


def test_donor_refuses_silent_or_unstable_drums_and_mismatched_native_geometry():
    grid, frames = grid_fixture(bars=8)
    silence = np.zeros((frames, 2), np.float32)
    with pytest.raises(ValueError, match='no_active_drum_donor'):
        D.select_donor(silence, silence, grid, 8000)
    alternating = np.repeat(np.asarray([.125, .001]*4, np.float32), 8000)
    drums = np.column_stack((np.pad(alternating, (0, frames-len(alternating))),)*2).astype(np.float32)
    with pytest.raises(ValueError, match='no_stable_active_four_or_eight_bar_donor'):
        D.select_donor(drums, silence, grid, 8000)
    with pytest.raises(ValueError, match='donor_geometry_mismatch'):
        D.select_donor(drums, silence[:-1], grid, 8000)


def test_decode_enforces_native_44100_stereo_before_ffmpeg_and_forbids_resampling(monkeypatch):
    calls = []
    def run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(stdout=json.dumps({'streams':[{'sample_rate':'44100', 'channels':2}]}).encode())
    monkeypatch.setattr(D.subprocess, 'run', run)
    pcm = np.zeros((10, 2), np.float32)
    monkeypatch.setattr(D.sf, 'read', lambda *args, **kwargs: (pcm, 44100))
    assert D.decode(Path('synthetic-input.mp3'), Path('synthetic-output.wav')) is pcm
    assert [Path(row[0][0]).name for row in calls] == ['ffprobe', 'ffmpeg']
    assert calls[0][1]['timeout'] == 30 and calls[1][1]['timeout'] == 180
    assert all(row[1]['check'] is True for row in calls)
    command = calls[1][0]
    assert command[command.index('-protocol_whitelist')+1] == 'file,pipe'
    assert '-ar' not in command and '-ac' not in command and '-n' in command and '-xerror' in command
    for rate, channels in ((48000, 2), (44100, 1)):
        calls.clear()
        monkeypatch.setattr(D.subprocess, 'run', lambda command, **kwargs:
            calls.append(command) or SimpleNamespace(stdout=json.dumps({'streams':[
                {'sample_rate':str(rate),'channels':channels}]}).encode()))
        with pytest.raises(ValueError, match='unsupported_native_rate_or_channels_no_resampling'):
            D.decode(Path('synthetic-input.mp3'), Path('synthetic-output.wav'))
        assert len(calls) == 1


def test_decode_rejects_decoder_clock_change_and_invalid_native_PCM(monkeypatch):
    monkeypatch.setattr(D.subprocess, 'run', lambda *args, **kwargs:
        SimpleNamespace(stdout=b'{"streams":[{"sample_rate":"44100","channels":2}]}'))
    monkeypatch.setattr(D.sf, 'read', lambda *args, **kwargs: (np.zeros((10, 2), np.float32), 48000))
    with pytest.raises(ValueError, match='decoded_native_clock_changed'):
        D.decode(Path('synthetic-input.mp3'), Path('synthetic-output.wav'))
    for value in (np.zeros((10, 1), np.float32), np.zeros((10, 2), np.float64),
                  np.full((10, 2), np.nan, np.float32), np.full((10, 2), np.inf, np.float32)):
        with pytest.raises(ValueError, match='invalid_native_stereo_PCM'):
            D.validate_pcm(value)


def test_reused_source_identity_mismatch_refuses_before_processing(monkeypatch):
    monkeypatch.setattr(D, 'identity', lambda path:dict(bytes=0,sha256='0'*64))
    with pytest.raises(ValueError,match='reused_source_identity_changed'):
        D.verify_reused_source(Path(__file__).resolve().parents[2])


def render_seam(tmp_path, monkeypatch, *, corrupt_body=False, handoff_failure=False, peak=-3.1):
    # Explicit software boundary: fake file bytes are not recordings/stems, and
    # decoder/model/meter/master seams do not provide real-media acceptance.
    import djai.intro_audio as IA
    import djai.intro_preparation as IP
    import djai.quality as Q
    inputs = tmp_path/'inputs'
    inputs.mkdir()
    frames = 24*44100
    arrays = dict(source=np.full((frames, 2), .25, np.float32),
        drums=np.full((frames, 2), .125, np.float32), bass=np.full((frames, 2), .015625, np.float32),
        other=np.full((frames, 2), .03125, np.float32), vocals=np.full((frames, 2), .0625, np.float32))
    rows = {}
    for role in arrays:
        path = inputs/(role+'.mp3')
        path.write_bytes(('synthetic software seam '+role).encode())
        rows[role] = dict(path=str(path), sha256=D.identity(path)['sha256'])
    beats = list(range(0, frames+1, 22050))
    rhythm = dict(status='complete', source_sha256=rows['source']['sha256'], analysis=dict(rhythm=dict(
        status='estimated', method='synthetic software seam', beats_seconds=[x/44100 for x in beats],
        downbeats_seconds=[x/44100 for x in beats[::4]])))
    rhythm_path=inputs/'rhythm.json'
    rhythm_path.write_text(json.dumps(rhythm), encoding='utf-8')
    job=dict(inputs=rows, rhythm=dict(path=str(rhythm_path), sha256=D.identity(rhythm_path)['sha256']))
    checks, decoded, masters = [], [], []
    monkeypatch.setattr(D, 'verify_reused_source', lambda repo: checks.append('pins_checked') or {})
    def decode(path, destination):
        decoded.append(Path(path).stem)
        return arrays[Path(path).stem]
    monkeypatch.setattr(D, 'decode', decode)
    cue=dict(cue_source_frame=176400, onset_frame=176400, pickup_frames=0, status='estimated')
    donor=dict(source_start_frame=0, source_end_frame=352800,
               bar_offsets_frames=list(range(0, 352801, 88200)), repeat=2, status='estimated')
    monkeypatch.setattr(D, 'select_vocal_cue', lambda *args: dict(cue))
    monkeypatch.setattr(D, 'select_donor', lambda *args: dict(donor))
    def pair(drums, other, rate, offsets):
        assert drums.shape == other.shape and rate == 44100
        base=np.concatenate((drums+other, drums+other)).astype(np.float32)
        return base, dict(final_bar_start_frame=617400, software_seam=True)
    def join(base, effect, source, other, cue_frame, final_bar, protected):
        return np.concatenate((base, source[cue_frame:])), dict(software_seam=True)
    intro=SimpleNamespace(pair_intro=pair,join_pair=join)
    real_outro=load('generic_outro_kernel_control',Path(__file__).resolve().parents[1]/'mvsep-outro-loop/runner.py')
    selection=dict(entry_frame=882000, previous_bar_frame=793800)
    outro=SimpleNamespace(analyze_tail=lambda *args, **kwargs:dict(software_seam=True),
                          select_tail_entry=lambda *args:dict(selection), assemble_outro=real_outro.assemble_outro)
    monkeypatch.setattr(D, 'load_adapter', lambda repo,name:intro if name=='mvsep-intro-loop' else outro)
    monkeypatch.setattr(IA, 'source_drum_sweep', lambda drums,rate,frames,final:
                        (np.zeros((frames,2),np.float32),dict(software_seam=True)))
    monkeypatch.setattr(IP, 'match_intro_levels', lambda base,effect,reference,rate,**kwargs:
                        (base,effect,dict(software_seam=True)))
    def audit(*args):
        return dict(status='failed_engineering_policy' if handoff_failure else 'passed_engineering_policy',
                    software_seam=True, momentary_delta_lu=4. if handoff_failure else 0.,short_term_delta_lu=0.)
    monkeypatch.setattr(IP, 'audit_intro_handoff',audit)
    def master(path,destination,**kwargs):
        raw,rate=sf.read(path,dtype='float32',always_2d=True)
        masters.append(dict(raw=raw.copy(),kwargs=kwargs))
        destination.mkdir()
        saved=(raw.astype(np.float64)*.5).astype(np.float32)
        if corrupt_body:
            saved[705600,0]+=.125
        wav,mp3=destination/'mastered.wav',destination/'mastered.mp3'
        sf.write(wav,saved,rate,subtype='FLOAT')
        mp3.write_bytes(b'explicit-encoded-software-seam-not-real-MP3')
        return dict(wav_path=str(wav),mp3_path=str(mp3),applied_gain_linear=.5,
                    normalize_peak=True,limiting_or_compression=False)
    monkeypatch.setattr(Q,'master_peak_copy',master)
    monkeypatch.setattr(Q,'loudness',lambda *args:dict(true_peak_dbfs=peak,software_seam=True))
    actual_info=sf.info
    monkeypatch.setattr(D.sf,'info',lambda path:SimpleNamespace(duration=1.)
                        if Path(path).suffix=='.mp3' else actual_info(path))
    return job,arrays,dict(checks=checks,decoded=decoded,masters=masters,cue=cue,donor=donor,selection=selection)


def test_connected_render_requires_five_distinct_real_paths_and_exact_hash_before_decode(tmp_path,monkeypatch):
    job,arrays,state=render_seam(tmp_path,monkeypatch)
    missing=json.loads(json.dumps(job));missing['inputs'].pop('bass')
    duplicate=json.loads(json.dumps(job));duplicate['inputs']['bass']=dict(duplicate['inputs']['drums'])
    wrong_hash=json.loads(json.dumps(job));wrong_hash['inputs']['source']['sha256']='0'*64
    injected=json.loads(json.dumps(job));injected['inputs']['source']['url']='https://attacker.invalid'
    for index,(value,reason) in enumerate([(missing,'five_real_local_input_roles_required'),
            (duplicate,'distinct_real_source_and_stem_paths_required'),
            (wrong_hash,'input_file_identity_mismatch'),(injected,'local_path_and_sha256_only')]):
        with pytest.raises(ValueError,match=reason):
            D.render_saved(value,tmp_path/f'refused-{index}')
    assert state['decoded']==[] and state['masters']==[]


def test_connected_render_rejects_native_mismatch_and_unbound_rhythm_before_editing(tmp_path,monkeypatch):
    job,arrays,state=render_seam(tmp_path,monkeypatch)
    original=arrays['bass'];arrays['bass']=original[:-1]
    with pytest.raises(ValueError,match='source_and_stem_native_geometry_mismatch_no_crop_or_pad'):
        D.render_saved(job,tmp_path/'bad-clock')
    arrays['bass']=original
    bad=json.loads(json.dumps(job));bad['rhythm']['sha256']='0'*64
    with pytest.raises(ValueError,match='rhythm_file_identity_mismatch'):
        D.render_saved(bad,tmp_path/'bad-rhythm')
    for role in arrays:
        arrays[role]=arrays[role][:10]
    with pytest.raises(ValueError,match='source_duration_outside_pilot_bound'):
        D.render_saved(job,tmp_path/'bad-duration')
    assert state['masters']==[]


def test_connected_render_preserves_full_source_body_under_one_final_gain_and_retains_limits(tmp_path,monkeypatch):
    job,arrays,state=render_seam(tmp_path,monkeypatch)
    before={role:D.identity(Path(row['path'])) for role,row in job['inputs'].items()}
    result=D.render_saved(job,tmp_path/'success')
    assert len(state['masters'])==1
    call=state['masters'][0]
    assert call['kwargs']==dict(ceiling_dbfs=-3.,export_mp3=True,normalize_peak=True)
    assert state['checks']==['pins_checked','pins_checked']
    assert set(state['decoded'])==set(D.ROLES)
    saved,rate=sf.read(tmp_path/'success/export/full.wav',dtype='float32',always_2d=True)
    expected=(arrays['source'][176400:793800].astype(np.float64)*.5).astype(np.float32)
    assert rate==44100 and np.array_equal(saved[705600:1323000],expected)
    assert result['original_body_verified_frames']==617400
    assert result['single_uniform_gain_no_compression'] is True
    assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False
    assert result['vocal_absence_established'] is False
    assert before=={role:D.identity(Path(row['path'])) for role,row in job['inputs'].items()}


def test_connected_nonuniform_body_gain_cannot_publish_result(tmp_path,monkeypatch):
    job,arrays,state=render_seam(tmp_path,monkeypatch,corrupt_body=True)
    with pytest.raises(ValueError,match='original_body_not_preserved_under_single_global_gain'):
        D.render_saved(job,tmp_path/'bad-gain')
    assert len(state['masters'])==1
    assert not (tmp_path/'bad-gain/export/RESULT.json').exists()


def test_connected_failed_saved_handoff_cannot_publish_result(tmp_path,monkeypatch):
    job,arrays,state=render_seam(tmp_path,monkeypatch,handoff_failure=True)
    with pytest.raises(ValueError,match='saved_handoff_exceeds_existing_3LU_policy'):
        D.render_saved(job,tmp_path/'bad-handoff')
    assert len(state['masters'])==1
    assert not (tmp_path/'bad-handoff/export/RESULT.json').exists()


def test_saved_peak_ceiling_rejects_nonfinite_numeric_meter_before_result(tmp_path,monkeypatch):
    job,arrays,state=render_seam(tmp_path,monkeypatch,peak=float('nan'))
    with pytest.raises(ValueError,match='saved_true_peak_ceiling_failed'):
        D.render_saved(job,tmp_path/'bad-peak')
    assert len(state['masters'])==1
    assert not (tmp_path/'bad-peak/export/RESULT.json').exists()


def test_original_file_change_during_render_refuses_before_result(tmp_path,monkeypatch):
    import djai.quality as Q
    job,arrays,state=render_seam(tmp_path,monkeypatch)
    master=Q.master_peak_copy
    def change_original(*args,**kwargs):
        result=master(*args,**kwargs)
        Path(job['inputs']['bass']['path']).write_bytes(b'synthetic changed file identity')
        return result
    monkeypatch.setattr(Q,'master_peak_copy',change_original)
    with pytest.raises(ValueError,match='input_changed_during_render'):
        D.render_saved(job,tmp_path/'bad-stability')
    assert len(state['masters'])==1
    assert not (tmp_path/'bad-stability/export/RESULT.json').exists()
