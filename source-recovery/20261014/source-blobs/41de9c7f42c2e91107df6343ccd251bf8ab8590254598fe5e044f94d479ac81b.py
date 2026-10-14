"""Finite genuine CLI controls; execution is owned by the parent's whole guard.

Authored meter/pulse/tone facts are TEST authorities, never learned eligibility.
The original30 tests remain unchanged. These controls do not render a customer
mix or claim that planned anchors equal exact phoneme placements.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import stat
import sys

import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
BASE = HERE/'test_intro_primitives.py'
BASE_SHA = '2194af35226e354462247121cd89b75e67314ea9c2eb00ebada33943a752fa3f'
OBSERVATION = ROOT/'.runtime/cloud-reports/rubberband-cli-observation.json'
OBSERVATION_SHA = '2e85bfc7522c47131bfd3a9eb98b1aac1f2fc8138770ff6b01ffd3d202a85751'
HELP = ROOT/'.runtime/cloud-reports/rubberband-cli-observation-help.stderr.txt'
HELP_SHA = 'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'
RATE = 44100
ANCHOR_TOLERANCE_FRAMES = 2205  # fixed50ms engineering observation, not word truth
LINEAR_RELATIVE_RMS_TOLERANCE = 2e-5

payload = BASE.read_bytes()
assert hashlib.sha256(payload).hexdigest() == BASE_SHA
NAME = '_variable_deck_original_fixture'
assert NAME not in sys.modules
spec = importlib.util.spec_from_file_location(NAME, BASE)
base = importlib.util.module_from_spec(spec)
sys.modules[NAME] = base
exec(compile(payload, str(BASE), 'exec'), base.__dict__)
source_authority = base.source_authority
modules = base.modules
composed = base.composed


@pytest.fixture(scope='module', autouse=True)
def original_fixture_lifetime(source_authority):
    try:
        yield
    finally:
        assert BASE.read_bytes() == payload and sys.modules[NAME] is base
        del sys.modules[NAME]


@pytest.fixture(scope='module')
def backend():
    raw = OBSERVATION.read_bytes()
    assert len(raw) == 1372 and hashlib.sha256(raw).hexdigest() == OBSERVATION_SHA
    assert hashlib.sha256(HELP.read_bytes()).hexdigest() == HELP_SHA
    observed = json.loads(raw)
    assert observed['path'] == '/usr/bin/rubberband'
    # Literal native receipt, not a PATH-selected executable or a fake process.
    native = Path(observed['path'])
    original = native.lstat()
    assert native.resolve() == native and stat.S_ISREG(original.st_mode) and original.st_nlink == 1
    assert all(p.resolve() == p and not p.is_symlink() and p.is_dir() for p in native.parents)
    assert original.st_size == 335368
    physical = observed['physical']
    def identity(row):
        return row.st_dev,row.st_ino,row.st_size,row.st_mtime_ns,row.st_ctime_ns,row.st_nlink
    assert identity(original) == tuple(physical[k] for k in ('device','inode','bytes','mtime_ns','ctime_ns','links'))
    assert hashlib.sha256(native.read_bytes()).hexdigest() == 'b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf'
    row = {'path': str(native), 'bytes': original.st_size,
        'sha256': 'b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf',
        'version': '3.1.2', 'version_output_sha256': '905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
        'help_output_sha256': HELP_SHA, 'capability': 'rubberband_offline_timemap',
        'execution_budget_seconds': 60.0}
    try:
        yield row
    finally:
        assert OBSERVATION.read_bytes() == raw
        assert identity(native.lstat()) == identity(original)
        assert hashlib.sha256(native.read_bytes()).hexdigest() == row['sha256']


@pytest.fixture(scope='module')
def tones(tmp_path_factory, source_authority):
    import numpy as np
    import soundfile as sf
    from djai.engine import analyze
    from djai.contracts import validate_report
    folder = tmp_path_factory.mktemp('variable-owned-tones')
    items = []
    first = None
    for index, (bpm, gain) in enumerate(((90, 1), (92, 1), (90, 32))):
        count = round(48*60/bpm*RATE)
        beats = [round(i*60/bpm*RATE) for i in range(49)]
        time = np.arange(count, dtype=np.float64)/RATE
        if index == 2:
            samples = first*32  # exact binary gain; same whole-event waveform
        else:
            samples = np.stack((.04*np.sin(2*np.pi*440*time),
                                .03*np.sin(2*np.pi*660*time)), axis=1)
            # Independently composed 5kHz beat transients are separated from
            # carrier bands. Each marker's centre is the original beat frame.
            for centre in beats[1:-1]:
                half = 441
                positions = np.arange(-half, half+1)
                pulse = .03*np.hanning(len(positions))*np.cos(2*np.pi*5000*positions/RATE)
                samples[centre-half:centre+half+1] += pulse[:, None]
            samples = samples.astype(np.float32)
            if index == 0:
                first = samples.copy()
        path = folder/f'owned-{index}.wav'
        sf.write(path, samples, RATE, subtype='FLOAT')
        ref = base.reference(path, frames=count, sample_rate_hz=RATE, channels=2)
        report = analyze(path, rhythm_method='baseline', use_cache=False,
            sound_tags=False, pitch=False, voice_activity=False, cache_root=folder/f'cache-{index}')
        validate_report(report)
        assert report['source']['sha256'] == ref['sha256']
        items.append({'source': ref, 'report': report, 'bpm': bpm, 'beat_frames': beats})
    original = base.canonical(items)
    try:
        yield {'items': items, 'folder': folder}
    finally:
        assert base.canonical(items) == original
        for item in items:
            assert base.reference(item['source']['path']) == {k:item['source'][k] for k in ('path','bytes','sha256')}


def prepared(modules, tones, folder, outgoing_index=0):
    from djai.mix_request import prepare_mix_request
    outgoing, incoming = tones['items'][outgoing_index], tones['items'][1]
    request = prepare_mix_request([Path(outgoing['source']['path']), Path(incoming['source']['path'])], duration_seconds=40)
    profiles = []
    for role, item in (('outgoing', outgoing), ('incoming', incoming)):
        pref = base.save(folder/(role+'-profile.json'), base.profile(item, 4))
        profiles.append({'source_reference': item['source'], 'bar_profile_reference': pref,
            'report_semantic_sha256': base.digest(item['report']), 'native_bpm': item['bpm'],
            'beat_unit': 'quarter_note', 'source_beat_frames': item['beat_frames']})
    window = modules['intro_contract'].resolve_intro_window(request, incoming['report'],
        source_reference=incoming['source'], bar_profile_reference=profiles[1]['bar_profile_reference'],
        qualification_policy_reference=base.reference(HERE/'qualification-policy.json'))
    assert window['status'] == 'test_only_eligible'
    returning = {'source_start_frame': 0, 'source_end_frame': incoming['beat_frames'][12],
        'source_beat_frames': incoming['beat_frames'][:13], 'bar_beat_indices': [0,4,8,12]}
    result = modules['tempo_clock'].build_pair_clock(*profiles,
        transition_start_frame=outgoing['beat_frames'][8], intro_bar_window=window,
        return_bar_window=returning, policy_reference=base.reference(HERE/'clock-policy.json'))
    assert result['status'] == 'planned_test_clock' and result['common_bpm'] == 91
    return result


def execute(modules, source, target, event, backend, monkeypatch):
    subject = modules['variable_deck']
    original = subject.subprocess.Popen
    calls = []
    def observe(command, *args, **kwargs):
        calls.append(deepcopy(command))
        return original(command, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(subject.subprocess, 'Popen', observe)
        result = subject.prepare_variable_deck(source, target.resolve(), event=event, backend_reference=backend)
    audio_calls = [row for row in calls if '-M' in row]
    assert len(audio_calls) == 1 and audio_calls[0] == result['command']
    assert '-p' in audio_calls[0] and audio_calls[0][audio_calls[0].index('-p')+1] == '0'
    return result


def read_result(result, source, event):
    import numpy as np
    import soundfile as sf
    assert result['schema'] == 'variable-deck-execution-v1' and result['status'] == 'complete'
    assert result['source_reference'] == source and result['event'] == event
    assert base.reference(result['path']) == {k:result[k] for k in ('path','bytes','sha256')}
    expected = event['output_end_frame']-event['output_start_frame']
    with sf.SoundFile(result['path']) as stream:
        assert (stream.frames, stream.samplerate, stream.channels, stream.subtype) == (expected,RATE,2,'FLOAT')
        audio = stream.read(dtype='float64', always_2d=True)
    assert np.isfinite(audio).all() and result['frames'] == result['raw_output_frames'] == expected
    assert result['tail_correction_frames'] == 0
    mapping = Path(result['timemap_reference']['path'])
    assert base.reference(mapping) == result['timemap_reference']
    original_relative = [{'source_frame':k['source_frame']-event['source_to_output_keyframes'][0]['source_frame'],
                          'output_frame':k['output_frame']-event['output_start_frame']}
                         for k in event['source_to_output_keyframes']]
    assert original_relative[0] == {'source_frame':0, 'output_frame':0}
    assert all(k['source_frame'] > 0 and k['output_frame'] > 0 for k in original_relative[1:])
    assert result['timemap_adapter'] == {
        'policy':'rubberband-r3-implicit-zero-origin-v1',
        'original_event_sha256':event['event_sha256'],
        'implicit_origin':{'source_frame':0,'output_frame':0},
        'original_relative_keyframes_sha256':base.digest(original_relative),
        'backend_positive_keyframe_count':len(original_relative)-1}
    expected_map = ''.join(f"{k['source_frame']} {k['output_frame']}\n"
                           for k in original_relative[1:]).encode('ascii')
    assert mapping.read_bytes() == expected_map
    assert result['executed_anchor_evidence']['status'] == 'unknown'
    assert result['transform_uncertainty']['status'] == 'unknown'
    diagnostic_original = base.reference(result['stderr_reference']['path'])
    assert diagnostic_original == result['stderr_reference']
    with Path(result['stderr_reference']['path']).open('rb') as stream:
        diagnostics = stream.read(1024*1024+1)
    assert len(diagnostics) == diagnostic_original['bytes'] <= 1024*1024 and result['returncode'] == 0
    assert hashlib.sha256(diagnostics).hexdigest() == diagnostic_original['sha256']
    # Independent oracle for the documented successful CLI frame summary.
    # Its literal "error: 0" is a measured frame residual, not an error notice.
    numeric = rb'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
    pattern = re.compile(rb'\s*in: (\d+), out: (\d+), ratio: ('+numeric+
                         rb'), ideal output: (\d+), error: ([+-]?\d+)\s*')
    summaries = []
    for line in diagnostics.splitlines():
        lower = line.lower()
        assert not any(word in lower for word in (b'clipping',b'reduced gain',b'restarting',
                                                   b'clamp',b'warning',b'notice'))
        matched = pattern.fullmatch(line)
        if matched is None:
            assert b'error:' not in lower
            continue
        incoming, outgoing, ratio, ideal, residual = matched.groups()
        ratio = float(ratio)
        assert math.isfinite(ratio) and ratio > 0
        assert int(incoming) == event['source_to_output_keyframes'][-1]['source_frame']-event['source_to_output_keyframes'][0]['source_frame']
        assert int(outgoing) == int(ideal) == expected and int(residual) == 0
        summaries.append(matched)
    assert len(summaries) == 1
    assert base.reference(result['stderr_reference']['path']) == diagnostic_original
    return audio


@pytest.mark.parametrize('role', ['outgoing_original', 'incoming_original_return'])
def test_real_continuous_variable_event_exact_frames_pitch_and_independent_beats(
        modules, tones, backend, tmp_path, monkeypatch, role):
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    clock = prepared(modules, tones, tmp_path)
    event = next(row for row in clock['prepared_events'] if row['role'] == role)
    source = tones['items'][0 if role == 'outgoing_original' else 1]['source']
    before = base.canonical([clock, source, backend])
    result = execute(modules, source, tmp_path/'executed.wav', event, backend, monkeypatch)
    audio = read_result(result, source, event)
    assert base.canonical([clock, source, backend]) == before
    if role == 'outgoing_original':
        phases = event['phase_regions']
        assert [row['event_id'] for row in phases] == ['outgoing_approach','outgoing_locked']
        assert phases[0]['source_end_frame'] == phases[1]['source_start_frame']
        assert phases[0]['output_end_frame'] == phases[1]['output_start_frame']
        assert len(event['source_to_output_keyframes']) == 37
    for channel, expected in enumerate((440,660)):
        middle = audio[RATE//2:-RATE//2,channel]
        power = np.abs(np.fft.rfft(middle*np.hanning(len(middle))))**2
        measured = np.fft.rfftfreq(len(middle),1/RATE)[int(np.argmax(power))]
        assert abs(measured-expected) < 2, (role,expected,measured)
    isolated = sosfiltfilt(butter(4,[4500,5500],btype='bandpass',fs=RATE,output='sos'),audio[:,0])
    energy = np.convolve(isolated**2,np.ones(441)/441,mode='same')
    for knot in event['source_to_output_keyframes'][1:-1]:
        intended = knot['output_frame']-event['output_start_frame']
        radius = RATE//6
        lo,hi = max(0,intended-radius),min(len(audio),intended+radius+1)
        measured = lo+int(np.argmax(energy[lo:hi]))
        assert energy[measured] > 1e-7
        assert abs(measured-intended) <= ANCHOR_TOLERANCE_FRAMES, (role,knot,measured)


def test_high_amplitude_whole_event_gain_is_reversible_without_hidden_clipping(
        modules, tones, backend, tmp_path, monkeypatch):
    import numpy as np
    lowdir = tmp_path/'low'; highdir = tmp_path/'high'; lowdir.mkdir(); highdir.mkdir()
    clocks = [prepared(modules, tones, lowdir, 0),prepared(modules, tones, highdir, 2)]
    outputs = []
    for index, folder, clock in ((0,lowdir,clocks[0]),(2,highdir,clocks[1])):
        event = next(row for row in clock['prepared_events'] if row['role']=='outgoing_original')
        result = execute(modules,tones['items'][index]['source'],folder/'output.wav',event,backend,monkeypatch)
        audio = read_result(result,tones['items'][index]['source'],event)
        gain = result['common_reversible_scale']
        assert gain['input_divisor'] == gain['output_multiplier'] and gain['independent_stem_normalization'] is False
        outputs.append(audio)
    expected = outputs[0]*32
    assert np.max(np.abs(outputs[1])) > 1
    error = float(np.sqrt(np.mean((outputs[1]-expected)**2)/np.mean(expected**2)))
    assert error < LINEAR_RELATIVE_RMS_TOLERANCE, error
    assert np.max(np.abs(outputs[1]-expected)) < 2e-4


def test_actual_generated_intro_asset_binds_same_window_and_exact_shared_clock(
        modules, composed, backend, tmp_path, monkeypatch):
    window, _, _ = base.admit(modules,composed,tmp_path)
    profiles = base.clock_profiles(composed,tmp_path,4)
    item = composed['items'][1]
    returning = {'source_start_frame':0,'source_end_frame':item['beat_frames'][12],
        'source_beat_frames':item['beat_frames'][:13],'bar_beat_indices':[0,4,8,12]}
    clock = modules['tempo_clock'].build_pair_clock(*profiles,
        transition_start_frame=composed['items'][0]['beat_frames'][8],intro_bar_window=window,
        return_bar_window=returning,policy_reference=base.reference(HERE/'clock-policy.json'))
    event = next(row for row in clock['prepared_events'] if row['role']=='incoming_generated_intro')
    assembled = modules['generated_intro'].prepare_generated_intro(window,
        separation_reference=item['separation_reference'],destination=(tmp_path/'intro.wav').resolve())
    manifest = base.save(tmp_path/'intro-manifest.json',assembled)
    source = {k:assembled[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels')}
    source.update(generated_intro_manifest_reference=manifest,window_sha256=window['window_sha256'])
    result = execute(modules,source,tmp_path/'intro-executed.wav',event,backend,monkeypatch)
    read_result(result,source,event)
    assert event['asset_reference'] is None and event['original_source_reference']==item['source']
    assert event['window_sha256']==window['window_sha256']
    assert [row['output_frame'] for row in event['source_to_output_keyframes']]==clock['shared_beat_frames']
    assert result['frames']==clock['transition_end_frame']-clock['transition_start_frame']
    serialized = base.canonical(result['retained_dependencies'])
    assert item['source']['sha256'].encode() in serialized
    assert manifest['sha256'].encode() in serialized
    for stem in item['separation']['stems']:
        assert stem['sha256'].encode() in serialized


@pytest.mark.parametrize('damage', ['event','backend','source'])
def test_changed_variable_authority_cannot_publish_audio(modules,tones,backend,tmp_path,damage):
    clock = prepared(modules,tones,tmp_path)
    event = deepcopy(clock['prepared_events'][0]); source = deepcopy(tones['items'][0]['source'])
    authority = deepcopy(backend)
    if damage == 'event': event['source_to_output_keyframes'][1]['output_frame'] += 1
    elif damage == 'backend': authority['sha256'] = '0'*64
    else: source['sha256'] = '0'*64
    target = (tmp_path/'refused.wav').resolve()
    with pytest.raises(ValueError):
        modules['variable_deck'].prepare_variable_deck(source,target,event=event,backend_reference=authority)
    assert not target.exists()
