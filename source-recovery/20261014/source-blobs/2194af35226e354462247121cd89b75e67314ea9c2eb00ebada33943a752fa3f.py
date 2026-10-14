"""Finite real-source/stem controls for the initial private intro primitives.

Meter, phrase boundaries and component labels are independently COMPOSED TEST
facts. Genuine basic analysis/request, physical WAVs and PCM sum are retained.
Clock results are PLANS: these tests never promote them to executed stretching.
Only the parent's guarded pytest run may create or decode the owned audio.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import types

import pytest

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'src/djai/__init__.py').is_file() and (p/'pyproject.toml').is_file())
HERE = Path(__file__).resolve().parent
SUBJECTS = ROOT/'development/generated-intro-tempo-candidate'
RATE = 44100
BEATS = 48


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def reference(path, **extra):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest(), **extra}


def save(path, value):
    path.write_bytes(canonical(value))
    return reference(path)


@pytest.fixture(scope='module', autouse=True)
def source_authority():
    paths = list((ROOT/'src/djai').rglob('*.py'))
    paths += [SUBJECTS/n for n in ('intro_contract.py', 'generated_intro.py', 'tempo_clock.py', 'variable_deck.py')]
    before = {p: p.read_bytes() for p in paths}
    original_members = {p.relative_to(ROOT/'src/djai').as_posix() for p in paths
                        if p.is_relative_to(ROOT/'src/djai')}
    try:
        yield
    finally:
        assert {p.relative_to(ROOT/'src/djai').as_posix()
                for p in (ROOT/'src/djai').rglob('*.py')} == original_members
        assert all(p.read_bytes() == raw for p, raw in before.items())


@pytest.fixture(scope='module')
def modules(source_authority):
    loaded = {}
    package = '_owned_intro_subject'
    assert package not in sys.modules
    shell = types.ModuleType(package)
    shell.__path__ = [str(SUBJECTS)]
    sys.modules[package] = shell
    for name in ('intro_contract', 'generated_intro', 'tempo_clock', 'variable_deck'):
        path = SUBJECTS/(name+'.py')
        private = package+'.'+name
        assert private not in sys.modules
        spec = importlib.util.spec_from_file_location(private, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[private] = module
        exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
        loaded[name] = module
    try:
        yield loaded
    finally:
        for name, module in loaded.items():
            assert sys.modules[package+'.'+name] is module
            del sys.modules[package+'.'+name]
        assert sys.modules[package] is shell
        del sys.modules[package]


@pytest.fixture(scope='module')
def composed(tmp_path_factory, source_authority):
    import numpy as np
    import soundfile as sf
    from djai.engine import analyze
    from djai.contracts import validate_report
    from djai.mix_request import prepare_mix_request
    folder = tmp_path_factory.mktemp('owned-intro-composition')
    items = []
    for index, bpm in enumerate((90, 92, 70, 130)):
        count = round(BEATS*60/bpm*RATE)
        beat_frames = [round(i*60/bpm*RATE) for i in range(BEATS+1)]
        time = np.arange(count, dtype=np.float64)/RATE
        drum = np.zeros((count, 2), dtype=np.float32)
        for frame in beat_frames[:-1]:
            size = min(128, count-frame)
            drum[frame:frame+size] = (.025*np.hanning(size))[:, None]
        signals = {'drums': drum}
        for name, frequency, amplitude in (
                ('bass', 110+40*index, .02), ('other', 330+110*index, .015),
                ('vocals', 660+220*index, .012)):
            signal = amplitude*np.sin(2*np.pi*frequency*time)
            signals[name] = np.stack((signal, .8*signal), axis=1).astype(np.float32)
        assert np.any(signals['vocals'][:beat_frames[1]])
        original = sum((row.astype(np.float64) for row in signals.values()),
                       np.zeros((count, 2), dtype=np.float64)).astype(np.float32)
        source = folder/f'original-{index}.wav'
        sf.write(source, original, RATE, subtype='FLOAT')
        source_ref = reference(source, frames=count, sample_rate_hz=RATE, channels=2)
        report = analyze(source, rhythm_method='baseline', use_cache=False,
                         sound_tags=False, pitch=False, voice_activity=False,
                         cache_root=folder/f'cache-{index}')
        validate_report(report)
        assert report['source']['sha256'] == source_ref['sha256']
        stems = []
        for name, samples in signals.items():
            path = folder/f'{index}-{name}.wav'
            sf.write(path, samples, RATE, subtype='FLOAT')
            stems.append({'name': name, **reference(path), 'frames': count,
                'sample_rate_hz': RATE, 'channels': 2, 'time_origin_seconds': 0,
                'normalization_applied': False})
        residual = float(np.sqrt(np.mean((sum((s.astype(np.float64) for s in signals.values()),
            np.zeros((count, 2)))-original)**2)/np.mean(original.astype(np.float64)**2)))
        separation = {'version': '1.0.0', 'status': 'complete', 'source': str(source),
            'source_sha256': source_ref['sha256'], 'canonical_path': str(source),
            'canonical_sha256': source_ref['sha256'], 'canonical_frames': count,
            'duration_seconds': count/RATE, 'stems': stems,
            'producer': {'kind': 'owned_aligned_test_stems', 'policy_id': 'owned-generated-intro-control-v1'},
            'configuration': {'method': 'independently_composed_test_components'},
            'reconstruction_relative_rms': residual,
            'limitations': ['No learned separation or vocal detector was run.']}
        separation_ref = save(folder/f'separation-{index}.json', separation)
        items.append({'source': source_ref, 'report': report, 'bpm': bpm,
            'beat_frames': beat_frames, 'separation': separation,
            'separation_reference': separation_ref})
    request = prepare_mix_request([Path(row['source']['path']) for row in items[:2]], duration_seconds=40)
    original_files = [row['source'] for row in items]
    original_files += [row['separation_reference'] for row in items]
    original_files += [reference(stem['path']) for row in items for stem in row['separation']['stems']]
    before = canonical({'request': request, 'items': items})
    try:
        yield {'request': request, 'items': items}
    finally:
        assert canonical({'request': request, 'items': items}) == before
        assert all(reference(row['path']) == {k:row[k] for k in ('path','bytes','sha256')}
                   for row in original_files)


def profile(item, numerator):
    return {'schema': 'owned-bar-phrase-control-v1', 'purpose': 'control_fixture_only',
        'policy_id': 'owned-generated-intro-control-v1', 'source_sha256': item['source']['sha256'],
        'report_semantic_sha256': digest(item['report']), 'sample_rate_hz': RATE,
        'source_frames': item['source']['frames'], 'beat_unit': 'quarter_note',
        'native_bpm': item['bpm'], 'meter': {'numerator': numerator, 'denominator': 4},
        'source_beat_frames': item['beat_frames'], 'bar_beat_indices': list(range(0, BEATS+1, numerator)),
        'phrase_bar_spans': [{'start_bar_index': 0, 'bar_count': 8}],
        'intro_status': 'starts_with_known_vocal',
        'coverage': [{'start_frame': 0, 'end_frame': item['source']['frames'],
                      'status': 'independently_composed'}]}


def admit(modules, composed, tmp_path, numerator=4, *, changed=None):
    item = composed['items'][1]
    value = profile(item, numerator)
    if changed is not None:
        changed(value)
    profile_ref = save(tmp_path/'profile.json', value)
    policy_ref = reference(HERE/'qualification-policy.json')
    before = canonical({'request': composed['request'], 'report': item['report'],
                        'source': item['source'], 'profile': profile_ref, 'policy': policy_ref})
    window = modules['intro_contract'].resolve_intro_window(composed['request'], item['report'],
        source_reference=item['source'], bar_profile_reference=profile_ref,
        qualification_policy_reference=policy_ref)
    assert canonical({'request': composed['request'], 'report': item['report'],
                      'source': item['source'], 'profile': profile_ref, 'policy': policy_ref}) == before
    return window, value, profile_ref


@pytest.mark.parametrize('numerator', [4, 3])
def test_eight_real_declared_bars_bind_original_request_and_full_report(modules, composed, tmp_path, numerator):
    window, value, ref = admit(modules, composed, tmp_path, numerator)
    item = composed['items'][1]
    assert window['status'] == 'test_only_eligible' and window['qualification'] == 'control_fixture_only'
    assert window['source_reference'] == item['source']
    assert window['request_sha256'] == composed['request']['request_sha256']
    assert window['report_semantic_sha256'] == digest(item['report'])
    assert window['bar_profile_reference'] == ref
    assert window['qualification_policy_reference'] == reference(HERE/'qualification-policy.json')
    assert window['bar_count'] == 8 and window['beat_count'] == numerator*8
    assert window['meter'] == value['meter'] and window['beat_unit'] == 'quarter_note'
    assert window['source_start_frame'] == 0 and window['source_end_frame'] == item['beat_frames'][numerator*8]
    assert window['source_beat_frames'] == item['beat_frames'][:numerator*8+1]
    assert window['bar_beat_indices'] == list(range(0, numerator*8+1, numerator))
    assert window['window_sha256'] == digest({k:v for k,v in window.items() if k != 'window_sha256'})


@pytest.mark.parametrize('missing', ['meter', 'phrase', 'coverage', 'intro'])
def test_unknown_musical_evidence_does_not_mint_an_intro(modules, composed, tmp_path, missing):
    def change(value):
        if missing == 'meter': value['meter'] = None
        elif missing == 'phrase': value['phrase_bar_spans'] = []
        elif missing == 'coverage': value['coverage'] = []
        else: value['intro_status'] = 'unknown'
    result, _, _ = admit(modules, composed, tmp_path, changed=change)
    assert result['status'] == 'unsupported' and result.get('reason')
    assert 'source_start_frame' not in result and 'window_sha256' not in result


@pytest.mark.parametrize('change', ['raw_profile', 'foreign_source', 'policy'])
def test_changed_authorities_fail_fatally_before_window_publication(modules, composed, tmp_path, change):
    item = composed['items'][1];value = profile(item, 4)
    if change == 'foreign_source': value['source_sha256'] = composed['items'][0]['source']['sha256']
    pref = save(tmp_path/'profile.json', value);qref = reference(HERE/'qualification-policy.json')
    if change == 'raw_profile': Path(pref['path']).write_bytes(b'{}')
    if change == 'policy':
        policy = json.loads((HERE/'qualification-policy.json').read_bytes());policy['bar_count'] = 4
        qref = save(tmp_path/'foreign-policy.json', policy)
    with pytest.raises(ValueError):
        modules['intro_contract'].resolve_intro_window(composed['request'], item['report'],
            source_reference=item['source'], bar_profile_reference=pref, qualification_policy_reference=qref)


@pytest.mark.parametrize('numerator', [4, 3])
def test_actual_intro_pcm_sums_only_incoming_owned_components(modules, composed, tmp_path, numerator):
    import numpy as np
    import soundfile as sf
    window, _, _ = admit(modules, composed, tmp_path, numerator)
    item = composed['items'][1];destination = (tmp_path/'intro.wav').resolve()
    result = modules['generated_intro'].prepare_generated_intro(window,
        separation_reference=item['separation_reference'], destination=destination)
    assert result['status'] == 'complete_test_control' and result['window'] == window
    assert result['included_stems'] == ['drums','bass','other'] and result['excluded_stems'] == ['vocals']
    assert result['normalization_applied'] is False
    assert result['separation_reference'] == item['separation_reference']
    assert {k:result[k] for k in ('path','bytes','sha256')} == reference(destination)
    first,last = window['source_start_frame'],window['source_end_frame']
    expected = np.zeros((last-first,2),dtype=np.float64)
    vocal = None
    for stem in item['separation']['stems']:
        with sf.SoundFile(stem['path']) as stream:
            stream.seek(first);samples = stream.read(last-first,dtype='float64',always_2d=True)
        if stem['name'] == 'vocals': vocal = samples
        else: expected += samples
    with sf.SoundFile(destination) as stream:
        assert (stream.frames,stream.samplerate,stream.channels,stream.subtype) == (last-first,RATE,2,'FLOAT')
        actual = stream.read(dtype='float64',always_2d=True)
    assert result['frames'] == last-first and np.isfinite(actual).all()
    np.testing.assert_array_equal(actual,expected.astype(np.float32).astype(np.float64))
    assert vocal is not None and np.max(np.abs(vocal)) > .005
    assert np.max(np.abs(actual-(expected+vocal))) > .005
    retained = result['retained_dependencies']
    serialized = canonical(retained)
    for row in item['separation']['stems']:
        assert row['sha256'].encode() in serialized
    assert item['source']['sha256'].encode() in serialized
    assert len(result['component_references']) == 3


@pytest.mark.parametrize('damage', ['source', 'stem_hash', 'frames', 'origin', 'normalization',
                                   'nonfinite', 'header_channels', 'foreign_stem', 'excluded_vocal_hash'])
def test_invalid_stem_chain_never_publishes_intro(modules, composed, tmp_path, damage):
    window, _, _ = admit(modules, composed, tmp_path)
    manifest = deepcopy(composed['items'][1]['separation'])
    if damage == 'source': manifest['source_sha256'] = composed['items'][0]['source']['sha256']
    elif damage == 'stem_hash': manifest['stems'][0]['sha256'] = '0'*64
    elif damage == 'frames': manifest['stems'][0]['frames'] -= 1
    elif damage == 'origin': manifest['stems'][0]['time_origin_seconds'] = .01
    elif damage == 'normalization': manifest['stems'][0]['normalization_applied'] = True
    elif damage == 'foreign_stem':
        # A fully hashed stem from another composition is still the wrong
        # original: copied full rows disagree with this canonical frame chain.
        manifest['stems'][0] = deepcopy(composed['items'][0]['separation']['stems'][0])
    elif damage == 'excluded_vocal_hash': manifest['stems'][3]['sha256'] = '0'*64
    else:
        import numpy as np
        import soundfile as sf
        row=manifest['stems'][0];samples,rate=sf.read(row['path'],dtype='float32',always_2d=True)
        if damage == 'nonfinite': samples[0,0]=np.nan
        else: samples=samples[:,:1]
        path=tmp_path/'invalid-original-stem.wav';sf.write(path,samples,rate,subtype='FLOAT')
        row.update(reference(path))
    ref = save(tmp_path/'damaged-separation.json',manifest);target=(tmp_path/'refused.wav').resolve()
    with pytest.raises(ValueError):
        modules['generated_intro'].prepare_generated_intro(window,separation_reference=ref,destination=target)
    assert not target.exists()


def clock_profiles(composed,tmp_path,numerator,indices=(0,1)):
    profiles=[]
    for index in indices:
        item=composed['items'][index]
        ref=save(tmp_path/f'clock-profile-{index}.json',profile(item,numerator))
        profiles.append({'source_reference':item['source'],'bar_profile_reference':ref,
            'report_semantic_sha256':digest(item['report']),'native_bpm':item['bpm'],
            'beat_unit':'quarter_note','source_beat_frames':item['beat_frames']})
    return profiles


@pytest.mark.parametrize('numerator',[4,3])
def test_pair_planned_clock_has_one_exact_locked_grid_and_gradual_native_return(modules,composed,tmp_path,numerator):
    window,_,_=admit(modules,composed,tmp_path,numerator)
    profiles=clock_profiles(composed,tmp_path,numerator);item=composed['items'][1]
    return_window={'source_start_frame':0,'source_end_frame':item['beat_frames'][12],
        'source_beat_frames':item['beat_frames'][:13],
        'bar_beat_indices':list(range(0,13,numerator))}
    # Start is independently fixed well beyond the four-beat approach.
    start=round(8*60/90*RATE)
    original=canonical({'profiles':profiles,'window':window,'return':return_window})
    result=modules['tempo_clock'].build_pair_clock(*profiles,transition_start_frame=start,
        intro_bar_window=window,return_bar_window=return_window,policy_reference=reference(HERE/'clock-policy.json'))
    assert canonical({'profiles':profiles,'window':window,'return':return_window})==original
    assert result['status']=='planned_test_clock' and result['common_bpm']==91
    expected=[start+round(Fraction(i*60*RATE,91)) for i in range(numerator*8+1)]
    assert result['shared_beat_frames']==expected
    assert result['transition_start_frame']==start and result['transition_end_frame']==expected[-1]
    assert result['shared_bar_beat_indices']==list(range(0,numerator*8+1,numerator))
    events={row['role']:row for row in result['events']}
    assert set(events)=={'outgoing_approach','outgoing_locked','incoming_generated_intro','incoming_original_return'}
    approach,locked,intro,returning=[events[n] for n in ('outgoing_approach','outgoing_locked','incoming_generated_intro','incoming_original_return')]
    assert approach['tempo_mode']=='variable_approach' and returning['tempo_mode']=='variable_return'
    assert locked['tempo_mode']==intro['tempo_mode']=='constant_locked'
    assert approach['output_end_frame']==locked['output_start_frame']==intro['output_start_frame']==start
    assert locked['output_end_frame']==intro['output_end_frame']==returning['output_start_frame']==expected[-1]
    assert intro['asset_reference'] is None and intro['asset_kind']=='generated_intro'
    assert intro['window_sha256']==window['window_sha256']
    assert intro['original_source_reference']==item['source']
    assert [k['output_frame'] for k in intro['source_to_output_keyframes']]==expected
    assert [k['output_frame'] for k in locked['source_to_output_keyframes']]==expected
    assert approach['source_to_output_keyframes'][-1]['source_frame']==locked['source_to_output_keyframes'][0]['source_frame']
    assert locked['original_source_reference']==composed['items'][0]['source']
    assert [k['source_frame'] for k in intro['source_to_output_keyframes']]==[
        x-window['source_start_frame'] for x in window['source_beat_frames']]
    for event in result['events']:
        knots=event['source_to_output_keyframes']
        assert len(knots)>=2 and knots[0]['output_frame']==event['output_start_frame']
        assert knots[-1]['output_frame']==event['output_end_frame']
        assert all(type(k['source_frame']) is type(k['output_frame']) is int for k in knots)
        assert all(a['source_frame']<b['source_frame'] and a['output_frame']<b['output_frame']
                   for a,b in zip(knots,knots[1:]))
    # Actual cumulative key-frame slopes, not copied BPM metadata, prove that
    # approach and return contain a gradual plan rather than scalar jumps.
    def slopes(event):
        k=event['source_to_output_keyframes']
        return [Fraction(b['source_frame']-a['source_frame'],b['output_frame']-a['output_frame'])
                for a,b in zip(k,k[1:])]
    a,b=slopes(approach),slopes(returning)
    assert len(a)==4 and len(b)==8 and len(set(a))>1 and len(set(b))>1
    assert all(Fraction(4,5)<=ratio<=Fraction(5,4) for ratio in a+b)
    assert a[0]<a[-1] and b[0]<b[-1]
    assert 'output_sha256' not in result and 'executed_anchor_evidence' not in result


@pytest.mark.parametrize('indices,status', [((2,3),'unsupported'),
                                           ((2,0),'planned_test_clock'),
                                           ((0,3),'planned_test_clock')])
def test_pair_policy_uses_each_genuine_native_source_and_can_use_intermediate_track(
        modules,composed,tmp_path,indices,status):
    from djai.mix_request import prepare_mix_request
    outgoing,incoming=[composed['items'][i] for i in indices]
    request=prepare_mix_request([Path(outgoing['source']['path']),Path(incoming['source']['path'])],
                                duration_seconds=40)
    pref=save(tmp_path/'incoming-profile.json',profile(incoming,4))
    window=modules['intro_contract'].resolve_intro_window(request,incoming['report'],
        source_reference=incoming['source'],bar_profile_reference=pref,
        qualification_policy_reference=reference(HERE/'qualification-policy.json'))
    assert window['status']=='test_only_eligible'
    profiles=clock_profiles(composed,tmp_path,4,indices)
    returning={'source_start_frame':0,'source_end_frame':incoming['beat_frames'][12],
               'source_beat_frames':incoming['beat_frames'][:13],
               'bar_beat_indices':[0,4,8,12]}
    result=modules['tempo_clock'].build_pair_clock(*profiles,
        transition_start_frame=outgoing['beat_frames'][8],intro_bar_window=window,
        return_bar_window=returning,policy_reference=reference(HERE/'clock-policy.json'))
    assert result['status']==status
    if status=='unsupported':
        assert result.get('reason') and not result.get('events')
    else:
        common=Fraction(outgoing['bpm']+incoming['bpm'],2)
        assert result['common_bpm']==float(common)
        assert all(Fraction(4,5)<=common/Fraction(i['bpm'])<=Fraction(5,4)
                   for i in (outgoing,incoming))
        events={row['role']:row for row in result['events']}
        assert events['outgoing_locked']['original_source_reference']==outgoing['source']
        assert events['incoming_generated_intro']['original_source_reference']==incoming['source']
        assert events['incoming_generated_intro']['window_sha256']==window['window_sha256']


def test_owned_fixture_reconstructs_and_begins_with_declared_vocal_component(composed):
    import numpy as np
    import soundfile as sf
    for item in composed['items']:
        original,_=sf.read(item['source']['path'],dtype='float64',always_2d=True)
        rebuilt=np.zeros_like(original)
        for stem in item['separation']['stems']:
            samples,rate=sf.read(stem['path'],dtype='float64',always_2d=True)
            assert rate==RATE and samples.shape==original.shape and np.isfinite(samples).all()
            rebuilt+=samples
            if stem['name']=='vocals': assert np.max(np.abs(samples[:item['beat_frames'][1]]))>.005
        residual=float(np.sqrt(np.mean((rebuilt-original)**2)/np.mean(original**2)))
        assert residual==item['separation']['reconstruction_relative_rms'] and residual<1e-6
