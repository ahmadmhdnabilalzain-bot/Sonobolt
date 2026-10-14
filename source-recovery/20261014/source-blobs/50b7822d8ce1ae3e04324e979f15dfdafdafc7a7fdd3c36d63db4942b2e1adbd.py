"""Finite synthetic-metadata controls; actual controller/R3/PCM gates are separate.

The accepted-word parser is canonical. Source descriptors and execution records
in this file are explicitly controlled metadata, not actual audio or processes.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import sys
from types import ModuleType, SimpleNamespace
import uuid

import pytest

HERE=Path(__file__).resolve().parent
FAMILY=HERE.parent
ROOT=FAMILY.parents[1]


def _bytes(value):
    return json.dumps(value,sort_keys=True,separators=(',', ':'),ensure_ascii=False,allow_nan=False).encode()


def _digest(value):
    return hashlib.sha256(_bytes(value)).hexdigest()


def _physical(path):
    s=path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not path.is_symlink() and path.resolve()==path
    parents=[]
    for parent in path.parents:
        p=parent.lstat()
        assert stat.S_ISDIR(p.st_mode) and not parent.is_symlink() and parent.resolve()==parent
        parents.append((str(parent),p.st_dev,p.st_ino,p.st_mode))
    return ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(parents))


@pytest.fixture(scope='module')
def subjects():
    held={}
    def retain(path,expected=None):
        before=_physical(path);data=path.read_bytes();assert _physical(path)==before
        if expected is not None:
            assert (len(data),hashlib.sha256(data).hexdigest())==(expected['bytes'],expected['sha256'])
        held[path]=(before,data)
        return data
    origin=json.loads(retain(FAMILY/'SOURCE-ORIGIN.json'))
    for name,row in origin['files'].items():
        assert row['path']==name and not Path(name).is_absolute() and '..' not in Path(name).parts
        retain(ROOT/name,row)
    source_names=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    test_names=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert len(source_names)==114 and len(test_names)==125
    assert source_names==origin['source_members'] and test_names==origin['test_members']
    assert all(name in origin['files'] for name in source_names+test_names)
    assert all(str((HERE/n).relative_to(ROOT)).replace('\\','/') in origin['files']
               for n in ('local_clock.py','word_projection.py','test_clock_words.py'))
    prefix='_original_clock_controls_'+uuid.uuid4().hex
    package=ModuleType(prefix);package.__path__=[str(HERE)];sys.modules[prefix]=package
    def load(name):
        spec=importlib.util.spec_from_file_location(prefix+'.'+name,HERE/(name+'.py'))
        module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
        return module
    try:
        yield SimpleNamespace(clock=load('local_clock'),words=load('word_projection'))
    finally:
        for name in list(sys.modules):
            if name==prefix or name.startswith(prefix+'.'):sys.modules.pop(name)
        for path,(before,data) in held.items():
            assert _physical(path)==before and path.read_bytes()==data and _physical(path)==before
        assert source_names==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
        assert test_names==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))


def _case(bpms=(90,92),duration=60,target=40,offset=.125):
    sources=[];tracks=[];reports=[]
    for i,bpm in enumerate(bpms):
        source={'path':'/controlled-original-'+str(i)+'.wav','bytes':12345+i,'sha256':('a' if i==0 else 'b')*64,
                'frames':duration*44100,'sample_rate_hz':44100,'channels':2,'subtype':'FLOAT'}
        track={'track_id':'t'+str(i),'source_path':source['path'],'source_sha256':source['sha256'],'source_bytes':source['bytes']}
        pulses=[float(Fraction(str(offset))+Fraction(k*60,bpm)) for k in range(2000)
                if Fraction(str(offset))+Fraction(k*60,bpm)<=duration]
        report={'schema_version':'0.2.0','source':{'sha256':source['sha256'],'duration_seconds':float(duration)},
            'analysis':{'rhythm':{'status':'estimated','bpm':float(bpm),'beats_seconds':pulses,'downbeats_seconds':[],
                'method':'controlled_metadata_pulses'},'structure':{'boundary_candidates':[]},'timbre':{'frames':[]}}}
        sources.append(source);tracks.append(track);reports.append(report)
    request={'tracks':tracks,'target_frames':target*44100};request['request_sha256']=_digest(request)
    inputref={'path':'/controlled-clock-inputs.json','bytes':123,'sha256':'c'*64}
    return request,reports,sources,inputref


def _plan(subjects,data):
    request,reports,sources,ref=data
    return subjects.clock.build_local_clock(request,reports,source_references=sources,clock_input_reference=ref)


def _lyrics(report,intervals,coverage=None):
    if coverage is None:coverage=(min(a for a,b in intervals),max(b for a,b in intervals))
    report['analysis']['lyrics']={'status':'complete','source_sha256':report['source']['sha256'],
        'duration_seconds':report['source']['duration_seconds'],
        'windows':[{'start_seconds':coverage[0],'end_seconds':coverage[1],'status':'transcribed_candidate',
            'segments':[{'start_seconds':coverage[0],'end_seconds':coverage[1],'status':'estimated',
                'words':[{'start_seconds':a,'end_seconds':b,'text':'controlled'} for a,b in intervals]}]}]}


def _fraction(row):
    return Fraction(row['numerator'],row['denominator'])


def test_near_pair_preserves_original_native_and_return_clock(subjects):
    data=_case();before=_bytes(data);plan=_plan(subjects,data)
    assert plan['status']=='planned_estimated_pulse_clock' and plan['common_bpm']=={'numerator':91,'denominator':1}
    assert plan['track_ids']==['t0','t1'] and len(plan['prepared_events'])==2
    outgoing,incoming=plan['prepared_events'];shared=plan['shared_pulse_frames']
    assert outgoing['output_start_frame']==0 and incoming['output_end_frame']==40*44100
    assert [r['phase'] for r in outgoing['phase_regions']]==['native_body','approach','locked_exit']
    assert [r['phase'] for r in incoming['phase_regions']]==['locked_entry','return','native_tail']
    for event,phase in ((outgoing,outgoing['phase_regions'][0]),(incoming,incoming['phase_regions'][-1])):
        assert event['asset_kind']=='original' and event['asset_reference'] in data[2]
        assert phase['source_end_frame']-phase['source_start_frame']==phase['output_end_frame']-phase['output_start_frame']>0
    assert [k['output_frame'] for k in outgoing['source_to_output_keyframes'][-5:]]==shared
    assert [k['output_frame'] for k in incoming['source_to_output_keyframes'][:5]]==shared
    assert plan['observations']['meter_status']==plan['observations']['phrase_status']=='unknown'
    assert subjects.clock.validate_clock(data[0],data[1],plan)==plan and _bytes(data)==before


def test_distant_pair_refuses_without_global_tempo_substitution(subjects):
    result=_plan(subjects,_case(bpms=(70,130)))
    assert result['status']=='unsupported' and result['prepared_events']==[]
    assert 'five percent' in result['reason'] and result['track_ids']==['t0','t1']


def test_unknown_and_quantized_duplicate_pulses_refuse(subjects):
    data=_case();data[1][1]['analysis']['rhythm'].update(status='unavailable',bpm=None,beats_seconds=[])
    result=_plan(subjects,data)
    assert result['status']=='unsupported' and result['observations']['pulse_status']=='unknown'
    data=_case(offset=.12);pulses=data[1][0]['analysis']['rhythm']['beats_seconds'];pulses[1]=pulses[0]+1e-9
    result=_plan(subjects,data)
    assert result['status']=='unsupported' and result['observations']['pulse_status']=='unknown'


def _check_dense_curve(event):
    """Independent rational position/endpoint and actual-secant invariants."""
    profile,=event['rate_transitions'];knots=event['source_to_output_keyframes']
    start,end=profile['source_start_frame'],profile['source_end_frame'];span=end-start
    q0,q1=_fraction(profile['start_output_per_source']),_fraction(profile['end_output_per_source'])
    assert q0==1/_fraction(profile['start_speed']) and q1==1/_fraction(profile['end_speed'])
    selected=[k for k in knots if start<=k['source_frame']<=end]
    assert len(selected)-1==profile['segment_count'] and 10<=profile['segment_count']<=4096
    assert selected[0]['source_frame']==start and selected[-1]['source_frame']==end
    assert selected[0]['output_frame']==profile['output_start_frame']
    assert selected[-1]['output_frame']==profile['output_end_frame']
    ideal=[];target_rates=[]
    for knot in selected:
        x=knot['source_frame']-start
        y=Fraction(profile['output_start_frame'])+q0*x+(q1-q0)*Fraction(x*x,2*span)
        assert abs(knot['output_frame']-y)<=Fraction(1,2)
        ideal.append(y);target_rates.append(1/(q0+(q1-q0)*Fraction(x,span)))
    assert target_rates[0]==_fraction(profile['start_speed'])
    assert target_rates[-1]==_fraction(profile['end_speed'])
    if target_rates[0]<=target_rates[-1]:assert all(a<=b for a,b in zip(target_rates,target_rates[1:]))
    else:assert all(a>=b for a,b in zip(target_rates,target_rates[1:]))
    for i,(left,right) in enumerate(zip(selected,selected[1:])):
        ds=right['source_frame']-left['source_frame'];do=right['output_frame']-left['output_frame']
        assert 0<ds<=882 and do>0
        assert abs(Fraction(do,ds)-(ideal[i+1]-ideal[i])/ds)<=Fraction(1,ds)
    speeds=[]
    for left,right in zip(knots,knots[1:]):
        ds=right['source_frame']-left['source_frame'];do=right['output_frame']-left['output_frame']
        assert ds>0 and do>0 and abs(ds-do)<=Fraction(do,20)+1
        speeds.append(Fraction(ds,do))
    assert all(abs(a-b)<=Fraction(1,200) for a,b in zip(speeds,speeds[1:]))
    if profile['phase']=='approach':
        assert _fraction(profile['start_speed'])==speeds[0]==1
        shared=event['source_to_output_keyframes'][-5:]
        assert _fraction(profile['end_speed'])==Fraction(shared[1]['source_frame']-shared[0]['source_frame'],
            shared[1]['output_frame']-shared[0]['output_frame'])
    else:
        assert profile['phase']=='return' and _fraction(profile['end_speed'])==speeds[-1]==1
        shared=event['source_to_output_keyframes'][:5]
        assert _fraction(profile['start_speed'])==Fraction(shared[-1]['source_frame']-shared[-2]['source_frame'],
            shared[-1]['output_frame']-shared[-2]['output_frame'])


def test_dense_ramp_native_shared_endpoints_monotone_target_and_actual_jump(subjects):
    data=_case();plan=_plan(subjects,data)
    assert plan['status']=='planned_estimated_pulse_clock'
    assert plan['observations']['pulse_status']=='estimated'
    assert plan['rate_transition_policy']['instantaneous_executed_bpm_continuity'] is False
    assert plan['rate_transition_policy']['maximum_actual_adjacent_speed_change']=={'numerator':1,'denominator':200}
    for event in plan['prepared_events']:_check_dense_curve(event)
    assert subjects.clock.validate_clock(data[0],data[1],plan)==plan


def test_dense_nonuniform_reported_intervals_retain_original_times(subjects):
    data=_case()
    for report in data[1]:
        pulses=report['analysis']['rhythm']['beats_seconds']
        for i in range(1,len(pulses)-1,3):pulses[i]+=1/44100
    original=_bytes(data);plan=_plan(subjects,data)
    assert plan['status']=='planned_estimated_pulse_clock' and _bytes(data)==original
    for event,report in zip(plan['prepared_events'],data[1]):
        _check_dense_curve(event)
        native=[round(Fraction(str(v))*44100) for v in report['analysis']['rhythm']['beats_seconds']]
        profile,=event['rate_transitions']
        assert all(value in native for value in profile['reported_pulse_frames'])
        assert len(set(b-a for a,b in zip(profile['reported_pulse_frames'],profile['reported_pulse_frames'][1:])))>1
        assert event['report_semantic_sha256']==_digest(report)


def test_reported_hop_quantization_and_infeasible_ramp_rates_refuse(subjects):
    # Canonical512/22050 analysis grid is1024 nativeframes. This TEST sequence
    # deliberately alternates28/29 hops; no claim that every real report does.
    data=_case();report=data[1][0];frames=[1024]
    for i in range(120):
        following=frames[-1]+(28 if i%2==0 else 29)*1024
        if following>60*44100:break
        frames.append(following)
    report['analysis']['rhythm']['beats_seconds']=[v/44100 for v in frames]
    original=_bytes(data);result=_plan(subjects,data)
    assert result['status']=='unsupported' and result['prepared_events']==[] and _bytes(data)==original
    assert 'bounded-rate' in result['reason'] and result['observations']['pulse_status']=='unknown'
    data=_case();data[1][1]['analysis']['rhythm']['beats_seconds'][1]+=.1
    original=_bytes(data);result=_plan(subjects,data)
    assert result['status']=='unsupported' and result['prepared_events']==[] and _bytes(data)==original
    # A tiny source interval cannot be represented by the declared gradual
    # raster. Refusal keeps the unchanged original reported clock visible.
    data=_case(bpms=(60000,60000),duration=1,target=1)
    result=_plan(subjects,data)
    assert result['status']=='unsupported' and result['prepared_events']==[]


def test_original_full_report_source_and_sealed_plan_bindings(subjects):
    data=_case();plan=_plan(subjects,data)
    altered=deepcopy(plan);altered['prepared_events'][0]['source_to_output_keyframes'][2]['output_frame']+=1
    altered['prepared_events'][0]['event_sha256']=_digest({k:v for k,v in altered['prepared_events'][0].items() if k!='event_sha256'})
    altered['clock_sha256']=_digest({k:v for k,v in altered.items() if k!='clock_sha256'})
    with pytest.raises(ValueError,match='deterministic'):subjects.clock.validate_clock(data[0],data[1],altered)
    reports=deepcopy(data[1]);reports[0]['analysis']['timbre']['provenance_note']='changed original report'
    with pytest.raises(ValueError,match='deterministic'):subjects.clock.validate_clock(data[0],reports,plan)
    data[2][0]['sha256']='d'*64
    with pytest.raises(ValueError,match='association'): _plan(subjects,data)


def test_exact_target_capacity_never_truncates_required_phases(subjects):
    for target in (2,150):
        result=_plan(subjects,_case(target=target))
        assert result['status']=='unsupported' and result['prepared_events']==[]
        assert result['target_frames']==target*44100 and result['track_ids']==['t0','t1']


def test_piecewise_projection_has_independent_rational_oracle(subjects):
    knots=[{'source_frame':s,'output_frame':o} for s,o in [(0,0),(100,200),(300,300),(400,500)]]
    assert subjects.words.project_frame(40,knots)==80
    assert subjects.words.project_frame(340,knots)==380
    assert subjects.words.project_frame(Fraction(601,2),knots)==301
    assert subjects.words.project_frame(100,knots)==200
    assert subjects.words.project_frame(300,knots)==300
    for point in (-1,401):
        with pytest.raises(ValueError):subjects.words.project_frame(point,knots)


def test_accepted_word_crosses_ramp_knots_with_unknown_coverage(subjects):
    data=_case();initial=_plan(subjects,data);region=initial['prepared_events'][0]['phase_regions'][1]
    start=(region['source_start_frame']+100)/44100;end=(region['source_end_frame']-100)/44100
    _lyrics(data[1][0],[(start,end)])
    plan=_plan(subjects,data);observed=subjects.words.observe_local_words(data[0],data[1],plan)
    subjects.words.require_safe(observed)
    row=observed['tracks'][0];interval=row['accepted_intervals'][0]
    assert region['output_start_frame']<_fraction(interval['output_start'])<_fraction(interval['output_end'])<region['output_end_frame']
    assert _fraction(interval['output_end'])-_fraction(interval['output_start'])!=Fraction(end-start)*44100
    assert row['coverage_status']=='unknown' and row['unknown_duration_frames']['numerator']>0
    assert observed['tracks'][1]['coverage_status']=='unknown' and observed['unknown_is_absence'] is False
    assert observed['paired_overlaps']['coverage_status']=='unknown'


def test_positive_cut_full_fade_and_master_fade_are_rejected(subjects):
    for kind in ('ingress','dry_exit','full_fade','master'):
        data=_case();plan=_plan(subjects,data);outgoing,incoming=plan['prepared_events']
        if kind=='ingress':
            t=incoming['original_source_start_frame']/44100;index=1;interval=(t-.01,t+.01)
        elif kind=='dry_exit':
            t=outgoing['original_source_end_frame']/44100;index=0;interval=(t-.01,t+.01)
        elif kind=='full_fade':
            phase=outgoing['phase_regions'][-1];index=0;interval=((phase['source_start_frame']+100)/44100,(phase['source_end_frame']-100)/44100)
        else:index=0;interval=(.01,.1)
        _lyrics(data[1][index],[interval]);plan=_plan(subjects,data)
        observed=subjects.words.observe_local_words(data[0],data[1],plan,master_fade_in_frames=22050 if kind=='master' else 0)
        assert observed['conflicts'] and observed['tracks'][index]['coverage_status']=='unknown'
        with pytest.raises(ValueError,match='accepted word'):subjects.words.require_safe(observed)
        if kind=='full_fade':assert any(r['kind']=='accepted_word_intersects_complete_outgoing_transition_fade' for r in observed['conflicts'])


def test_paired_positive_union_retains_unknown_without_duplicate_cost(subjects):
    data=_case(bpms=(120,120),offset=0);plan=_plan(subjects,data);outgoing,incoming=plan['prepared_events']
    start=outgoing['phase_regions'][-1]['source_start_frame']/44100
    _lyrics(data[1][0],[(start+.5,start+1.5),(start+.5,start+1.5)])
    _lyrics(data[1][1],[(.5,1.5)])
    plan=_plan(subjects,data);observed=subjects.words.observe_local_words(data[0],data[1],plan)
    pair=observed['paired_overlaps']
    assert pair['paired_duration_frames']=={'numerator':44100,'denominator':1}
    assert pair['positive_pair_union_piece_count']==1 and pair['coverage_status']=='unknown'
    assert all(v['unknown_duration_frames']['numerator']>0 for v in pair['source_regions'])
    with pytest.raises(ValueError):subjects.words.require_safe(observed)
    # Merely touching endpoints cannot create positive overlap.
    _lyrics(data[1][1],[(1.5,2.0)]);plan=_plan(subjects,data)
    assert subjects.words.observe_local_words(data[0],data[1],plan)['paired_overlaps']['paired_duration_frames']['numerator']==0


def test_actual_execution_schema_and_relative_map_must_match_original_decision(subjects):
    data=_case();plan=_plan(subjects,data);observed=subjects.words.observe_local_words(data[0],data[1],plan)
    executions=[]
    for event in plan['prepared_events']:
        knots=event['source_to_output_keyframes'];relative=[{'source_frame':k['source_frame']-knots[0]['source_frame'],
            'output_frame':k['output_frame']-knots[0]['output_frame']} for k in knots]
        frames=event['output_end_frame']-event['output_start_frame']
        executions.append({'schema':'variable-deck-execution-v1','status':'complete','event':deepcopy(event),
            'source_reference':deepcopy(event['asset_reference']),'frames':frames,'raw_output_frames':frames,
            'sample_rate_hz':44100,'channels':2,'tail_correction_frames':0,
            'timemap_adapter':{'policy':'rubberband-r3-implicit-zero-origin-v1','original_event_sha256':event['event_sha256'],
                'implicit_origin':{'source_frame':0,'output_frame':0},'original_relative_keyframes_sha256':_digest(relative),
                'backend_positive_keyframe_count':len(relative)-1}})
    # Explicit TEST execution descriptors qualify association arithmetic only.
    assert subjects.words.verify_execution_maps(data[0],data[1],plan,executions,observed)==observed
    for change in ('map','event','padding','source'):
        rows=deepcopy(executions)
        if change=='map':rows[1]['timemap_adapter']['original_relative_keyframes_sha256']='d'*64
        elif change=='event':rows[0]['event']['source_to_output_keyframes'][2]['output_frame']+=1
        elif change=='padding':rows[1]['tail_correction_frames']=1
        else:rows[0]['source_reference']['sha256']='e'*64
        with pytest.raises(ValueError):subjects.words.verify_execution_maps(data[0],data[1],plan,rows,observed)
