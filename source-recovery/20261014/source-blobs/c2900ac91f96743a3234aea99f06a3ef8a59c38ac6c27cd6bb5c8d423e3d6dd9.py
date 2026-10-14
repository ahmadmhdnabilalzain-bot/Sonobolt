"""Eight preregistered controls, run only in root's admitted cloud pytest.

The natural model is not loaded. These controls construct owned native audio
and explicit TEST learned-logit estimates; official minimal/DBN postprocessing,
signal extraction, ambiguity decisions, historical scoring and file proof are
real. Composition labels are held by the test/scoring side, never audit_case.
Failure of a blind musical negative is retained, not a reason to tune this run.
"""
from copy import deepcopy
import hashlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
RATE = 44100


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def identity(path):
    data = path.read_bytes()
    return {'path': str(path.resolve()), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def put(path, value):
    raw = value if isinstance(value, bytes) else encoded(value)
    with path.open('xb') as out:
        out.write(raw)
    return identity(path)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    origin_bytes = (HERE/'SOURCE-ORIGIN.json').read_bytes()
    origin = json.loads(origin_bytes)
    retained = {}
    for relative, row in origin['files'].items():
        payload = (ROOT/relative).read_bytes()
        assert len(payload) == row['bytes'] and hashlib.sha256(payload).hexdigest() == row['sha256']
        retained[relative] = payload
    members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    assert members == origin['source_members'] and len(members) == 114
    try:
        yield
    finally:
        assert (HERE/'SOURCE-ORIGIN.json').read_bytes() == origin_bytes
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) == members
        assert all((ROOT/name).read_bytes() == raw for name, raw in retained.items())


@pytest.fixture(scope='module')
def subjects(source_epoch):
    return SimpleNamespace(audit=load(HERE/'bar_audit.py', '_finite_bar_audit'),
                           driver=load(HERE/'audit_saved.py', '_finite_saved_driver'),
                           bootstrap=load(HERE/'run_audit.py', '_finite_saved_bootstrap'))


def compose(directory, pulse_frames, down_frames, *, loud_frames=(), duration_frames=850,
            omitted_audio=(), omitted_logits=(), silent=False):
    """Facts compose a TEST source/logit pair; no facts are inference parameters."""
    import numpy as np
    import soundfile as sf
    directory.mkdir()
    waveform = np.zeros(duration_frames*882, dtype=np.float64)
    n = np.arange(-440, 441)
    # Three independently active frequency bands, identical fixed envelope.
    burst = np.exp(-(n/110.)**2)*(np.cos(2*np.pi*110*n/RATE)
                                +np.cos(2*np.pi*900*n/RATE)
                                +np.cos(2*np.pi*5000*n/RATE))*.035
    if not silent:
        for frame in pulse_frames:
            if frame in omitted_audio:
                continue
            center = frame*882
            if center-440 >= 0 and center+441 <= len(waveform):
                waveform[center-440:center+441] += burst*(4 if frame in loud_frames else 1)
    path = directory/'owned.wav'; sf.write(path, waveform, RATE, subtype='FLOAT')
    samples, rate = sf.read(path, dtype='float64', always_2d=False)
    assert rate == RATE and len(samples) == len(waveform)
    source = identity(path)
    model = put(directory/'TEST-learned-boundary.bytes', b'No trained model; composed logit control only.\n')
    beat = [-12.0]*duration_frames; down = [-12.0]*duration_frames
    if not silent:
        for frame in pulse_frames:
            if frame not in omitted_logits:
                beat[frame] = 12.0
        for frame in down_frames:
            if frame not in omitted_logits:
                down[frame] = 12.0
    logits = {'schema':'original-beat-this-logits-v1','fps':50,
        'beat_logits':beat,'downbeat_logits':down,'source_reference':source,
        'model_reference':model,'analysis_sample_rate_hz':22050,
        'native_source_clock':{'source_duration_seconds':len(samples)/RATE,
            'source_sha256':source['sha256'],'source_timeline':{
                'frames':len(samples),'sample_rate_hz':RATE,'channels':1,
                'duration_seconds':len(samples)/RATE,'method':'owned_control_native_header'}}}
    logit_ref = put(directory/'logits.json',logits)
    return SimpleNamespace(samples=samples, rate=rate, source=source,
        model=model, logits=logits, logit_ref=logit_ref, directory=directory)


def baseline_outputs(logits):
    import torch
    from beat_this.model.postprocessor import Postprocessor
    result = {}
    for name, kind in [('minimal','minimal'),('joint_dbn','dbn')]:
        beat, down = Postprocessor(type=kind,fps=50)(
            torch.tensor(logits['beat_logits'],dtype=torch.float32),
            torch.tensor(logits['downbeat_logits'],dtype=torch.float32))
        result[name] = {'beats_seconds':beat.tolist(),'downbeats_seconds':down.tolist()}
    return result


def observe(subjects, control):
    baselines = baseline_outputs(control.logits)
    before = encoded(control.logits),encoded(baselines),control.samples.tobytes()
    observation = subjects.audit.audit_case(control.samples, control.rate, control.logits, baselines)
    assert before == (encoded(control.logits),encoded(baselines),control.samples.tobytes())
    assert identity(Path(control.source['path'])) == control.source
    assert observation['decision']['provider_qualification'] == 'unknown'
    assert observation['decision']['automatic_profiles'] == 0
    assert observation['decision']['original_events_retimed_or_inserted'] is False
    assert [h['name'] for h in observation['hypotheses']] == list(subjects.audit.ORDER)
    for h in observation['hypotheses'][:2]:
        assert h['fixed_group'] is None and all(b['semantic_meter']=='unknown' for b in h['bars'])
        assert h['raw_decoder_events'] == baselines[h['name']]
    return observation,baselines


def regular(directory, **kwargs):
    # All2/3/4/6 subgroup rates lie inside unchanged55..215;12-subpulse source.
    return compose(directory,list(range(40,809,8)),list(range(40,809,96)),**kwargs)


def assert_reference_clock(observation, actual_endpoints):
    """Blind post-inference falsification; reference labels never enter audit."""
    for window in observation['decision']['agreed_windows']:
        times = window['anchor_endpoint_seconds']
        matches = [actual_endpoints[i:i+9] for i in range(max(0,len(actual_endpoints)-8))
                   if all(abs(a-b) <= .02 for a,b in zip(actual_endpoints[i:i+9],times))]
        assert len(matches) == 1, 'False experimental bar-clock admission on blind control'


def test_c1_notation_invariance_and_reached_bar_agreement(subjects,tmp_path):
    control = regular(tmp_path/'c1')
    observation,_ = observe(subjects,control)
    # The composer's two alternative notation labels exist only here after inference.
    notation_a,notation_b = {'numerator':2,'denominator':2},{'numerator':4,'denominator':4}
    assert notation_a != notation_b
    assert set(inspect.signature(subjects.audit.audit_case).parameters) == {'samples','sample_rate','logits','baselines'}
    assert observation['decision']['notation'] == 'unknown'
    assert observation['decision']['agreed_windows'], 'Positive clock route must be reached before accepting negatives'
    assert_reference_clock(observation,[f/50 for f in range(40,809,96)])
    assert subjects.audit.decide(deepcopy(observation['hypotheses']),deepcopy(observation['features'])) == observation['decision']


def test_c2_midpoint_support_is_observed_not_inserted(subjects,tmp_path):
    present = regular(tmp_path/'present')
    missing = regular(tmp_path/'missing',omitted_audio=(48,),omitted_logits=(48,))
    first,_ = observe(subjects,present); second,_ = observe(subjects,missing)
    yes = subjects.audit.associations([48/50],present.logits['beat_logits'])[0]
    no = subjects.audit.associations([48/50],missing.logits['beat_logits'])[0]
    assert yes['peak']['index'] == 48 and no['peak'] is None
    assert present.source['sha256'] != missing.source['sha256']
    assert first['features'] != second['features']
    for h in second['hypotheses']:
        for event in h['beat_associations']:
            if event['logit_frame'] == 48:
                assert event['peak'] is None
    assert second['decision']['original_events_retimed_or_inserted'] is False


def test_c3_loud_offbeat_is_not_a_downbeat_rule(subjects,tmp_path):
    control = regular(tmp_path/'c3',loud_frames=tuple(range(48,809,96)))
    observation,_ = observe(subjects,control)
    assert max(abs(control.samples[48*882-440:48*882+441])) > max(abs(control.samples[40*882-440:40*882+441]))
    assert_reference_clock(observation,[f/50 for f in range(40,809,96)])
    assert all(h['semantic_meter']=='unknown' for h in observation['hypotheses'])


def test_c4_group_ambiguity_and_out_of_family_are_blind(subjects,tmp_path):
    normal,_ = observe(subjects,regular(tmp_path/'grouped'))
    assert normal['decision']['notation'] == 'unknown'
    assert set(h['fixed_group'] for h in normal['hypotheses']) == {None,2,3,4,6}
    # Seven pulses per true cycle; hidden composition fact is used only below.
    odd_downs = list(range(40,1001,112))
    assert len(odd_downs) >= 9
    odd = compose(tmp_path/'odd',list(range(40,1001,16)),odd_downs,duration_frames=1050)
    observation,_ = observe(subjects,odd)
    assert observation['decision']['agreed_windows'] == [], 'Out-of-family false admission blocks qualification'


def test_c5_pickup_and_meter_change_do_not_become_one_clock(subjects,tmp_path):
    change = 424
    beats = list(range(40,change,8))+list(range(change,889,16))
    downs = list(range(40,change,96))+list(range(change,873,112))
    assert len(downs) == 9 and downs[4] == change
    control = compose(tmp_path/'c5',beats,downs,duration_frames=950)
    observation,_ = observe(subjects,control)
    assert min(beats) > 0
    for h in observation['hypotheses']:
        assert h['beats_seconds'] == [t for t in h['raw_decoder_events']['beats_seconds'] if t <= len(control.samples)/RATE]
    for w in observation['decision']['agreed_windows']:
        assert not w['anchor_endpoint_seconds'][0] < change/50 < w['anchor_endpoint_seconds'][-1], 'False eight-bar admission across hidden meter change'


def test_c6_missing_endpoint_and_silence_remain_insufficient(subjects,tmp_path):
    # Exactly nine potential bar endpoints; remove final downbeat evidence.
    endpoint = 40+8*96
    missing = regular(tmp_path/'last_missing',omitted_audio=(endpoint,),omitted_logits=(endpoint,))
    observed,_ = observe(subjects,missing)
    assert not observed['decision']['agreed_windows']
    silent = regular(tmp_path/'silence',silent=True)
    quiet,_ = observe(subjects,silent)
    assert quiet['decision']['status'] == 'insufficient_eight_bar_evidence'
    assert quiet['decision']['common_feature_centers'] == []
    assert all(h['beat_associations'] == [] for h in quiet['hypotheses'])


def test_c7_original_authority_and_reference_order(subjects,tmp_path):
    h = subjects.driver._helper()
    ledger_module = load(HERE/'authority.py','_finite_bar_ledger')
    control = regular(tmp_path/'c7')
    observation,baselines = observe(subjects,control)
    retained = {}; fixed = tmp_path/'retained'; fixed.mkdir()
    # Genuine byte proof covers three independent original authorities.
    rows = [control.source,control.logit_ref,control.model]
    for row in rows:h['retain'](row['path'],retained,row)
    ledger = ledger_module.AuthorityLedger(h,retained,{'files':rows},[r['path'] for r in rows])
    with pytest.raises(ValueError,match='before'):
        ledger.require_reference_gate()
    owned=tmp_path/'saved';owned.mkdir()
    published=[subjects.driver._publish_observation(h,owned,index,observation,retained) for index in range(2)]
    assert len(list(owned.glob('*.json'))) == 16
    # Explicit TEST reference epoch constructed after the genuine inference outputs.
    labels={'file_metadata':{'duration':17.0},'annotations':[{'namespace':'beat_position','data':[
        {'time':i*.5,'value':{'position':i%4+1,'measure':i//4+1,'num_beats':4,'beat_units':4}} for i in range(34)]}]}
    label_ref=put(fixed/'labels.json',labels)
    measurement={'bars':8,'beat_tolerance_seconds':.07,'downbeat_tolerance_seconds':.07,'duration_tolerance_seconds':.05}
    clock=control.logits['native_source_clock']; prior_refs={}; old_decoders={}
    for name,raw in baselines.items():
        projection={'analysis':{'rhythm':{'beats_seconds':raw['beats_seconds'],'downbeats_seconds':raw['downbeats_seconds']}}}
        reference=put(fixed/(name+'-old.json'),{'source_projected_prediction':projection})
        prior_refs[name]=reference
        old_decoders['dbn' if name=='joint_dbn' else name]={'prediction_reference':reference,
            'scores':h['score_reference'](labels,projection,clock,measurement)}
    cases=[{'id':str(i),'source_reference':control.source,'annotation_reference':label_ref,
        'native_source_clock':clock,'baseline_references':prior_refs,'observation_references':published[i]} for i in range(2)]
    original=put(fixed/'historical-reference-derived-result.json',{'cases':[
        {'id':str(i),'source_reference':control.source,'decoders':old_decoders} for i in range(2)]})
    for reference in [label_ref,original,*prior_refs.values()]:h['retain'](reference['path'],retained,reference)
    admitted={original['path']:original}; saved={'original_result_reference':original}
    body_reads=[]; actual_read=h['read_json']; observed_h=dict(h)
    def observe_read(reference, originals):
        if reference['path'] in {label_ref['path'],original['path']}:
            body_reads.append(reference['path'])
        return actual_read(reference,originals)
    observed_h['read_json']=observe_read
    with pytest.raises(ValueError,match='before'):
        subjects.driver._score_observations(observed_h,cases,saved,retained,ledger,admitted,
                                           {'measurement':measurement},lambda:None)
    assert body_reads==[]
    ledger.full('before_reference')
    subjects.driver._score_observations(observed_h,cases,saved,retained,ledger,admitted,
                                       {'measurement':measurement},lambda:None)
    assert body_reads==[original['path'],label_ref['path'],label_ref['path']]
    assert all(set(c['new_hypothesis_T05_diagnostics'])=={'dbn2','dbn3','dbn4','dbn6'} for c in cases)
    assert all(set(c['original_scores_unchanged'])=={'minimal','joint_dbn'} for c in cases)
    for name,original_row in zip(['source','logits','checkpoint'],rows):
        # Fresh private ledger per negative, never rebase a failed original ledger.
        folder=tmp_path/('negative-'+name);folder.mkdir()
        row=put(folder/'original.bin',Path(original_row['path']).read_bytes());saved={}
        h['retain'](row['path'],saved,row)
        authority=ledger_module.AuthorityLedger(h,saved,{'files':[row]},[row['path']])
        Path(row['path']).write_bytes(b'changed original '+name.encode())
        with pytest.raises(ValueError,match='changed|rebased'):
            authority.full('before_reference')
        with pytest.raises(ValueError,match='before'):
            authority.require_reference_gate()
    # The actual bootstrap finalizer must retract its original complete journal
    # when a late original authority changes; a foreign replacement survives.
    for replacement in (False,True):
        folder=tmp_path/('terminal-replacement' if replacement else 'terminal-original');folder.mkdir()
        original_source=put(folder/'original.bytes',b'original terminal authority');saved={}
        h['retain'](original_source['path'],saved,original_source)
        terminal=ledger_module.AuthorityLedger(h,saved,{'files':[original_source]},[original_source['path']])
        terminal.full('before_reference')
        result=h['publish'](folder/'results.json',{'status':'complete_test_control'},saved)
        terminal.full('terminal')
        Path(original_source['path']).write_bytes(b'late changed terminal authority')
        if replacement:
            replacement_path=folder/'foreign.tmp'
            put(replacement_path,b'independent replacement must survive')
            os.replace(replacement_path,Path(result['path']))
            foreign=identity(Path(result['path']))
        stream_ids=[(os.fstat(fd).st_dev,os.fstat(fd).st_ino,os.fstat(fd).st_mode) for fd in (1,2)]
        with pytest.raises(ValueError,match='changed|rebased'):
            subjects.bootstrap._finish_result(result,saved,stream_ids,terminal,
                (terminal,terminal._identity),0,float('inf'))
        if replacement:
            assert identity(Path(foreign['path']))==foreign
        else:
            assert not Path(result['path']).exists()
    assert observation['decision']['provider_qualification']=='unknown'


def test_c8_tempo_caps_cannot_select_a_metrical_alias(subjects,tmp_path):
    control=regular(tmp_path/'c8');observation,_=observe(subjects,control)
    rates={h['name']:60/((h['beats_seconds'][-1]-h['beats_seconds'][0])/(len(h['beats_seconds'])-1))
           for h in observation['hypotheses'] if len(h['beats_seconds'])>1}
    assert len(rates)==6 and max(rates.values())>min(rates.values())*1.5
    original=encoded(observation['decision'])
    # Opponent tempi and a cap are scoring-side facts; the inference API has no route for them.
    for opponent,cap in [(62.5,2.0),(125.0,2.0),(187.5,2.0)]:
        matching={n for n,r in rates.items() if abs(r-opponent)<=cap}
        assert isinstance(matching,set)
        assert encoded(subjects.audit.decide(observation['hypotheses'],observation['features']))==original
    assert observation['decision']['tempo_cap_alias_selection'] is False
    assert observation['decision']['intro_eligibility']=='unknown'
