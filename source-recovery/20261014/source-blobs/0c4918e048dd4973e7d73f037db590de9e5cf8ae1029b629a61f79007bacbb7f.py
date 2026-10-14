"""Independent actual diagnostic metadata audit; no scorer or features executed."""
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'.runtime/timing-extent-diagnostic-actual'
PREFIX='/workspaces/djai-engine/'
IDS=('02','03','04','05','06','15','16','23')
GUARD='e2d305bae37849c6aa630438854a885a'
ledger={};buffers={}
def stamp(p):
    s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink() and p.resolve()==p
    parents=[]
    for a in p.parents:
        v=a.lstat();assert stat.S_ISDIR(v.st_mode) and not a.is_symlink() and a.resolve()==a
        parents.append((str(a),v.st_dev,v.st_ino,v.st_mode))
    return ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(parents))
def read(p):
    if p not in buffers:
        before=stamp(p);assert before[0][4]<=16*1024**2
        raw=p.read_bytes();assert stamp(p)==before and len(raw)==before[0][4]
        ledger[p]=before;buffers[p]=raw
    return buffers[p]
def decode(p):return json.loads(read(p),parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def ref(p,spelling=None):
    raw=read(p);return dict(path=spelling or p.relative_to(ROOT).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def verify(r):assert ref(ROOT/r['path'])=={k:r[k] for k in ('path','bytes','sha256')}
def cloud(rel):return ref(ROOT/rel,PREFIX+rel)
def finite(value):
    if isinstance(value,dict):
        for v in value.values():finite(v)
    elif isinstance(value,list):
        for v in value:finite(v)
    elif type(value) is float:assert math.isfinite(value)
def rational(value):
    assert set(value)=={'numerator','denominator'} and type(value['numerator']) is int and type(value['denominator']) is int and value['denominator']>0

guard_dir=HERE/('guarded-'+GUARD)
guard=decode(guard_dir/'result.json');stdout=read(guard_dir/'stdout.txt');stderr=read(guard_dir/'stderr.txt')
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
assert guard['stdout_sha256']==hashlib.sha256(stdout).hexdigest() and guard['stderr_sha256']==hashlib.sha256(stderr).hexdigest()
assert stderr==b'' and len(stdout.splitlines())==1
footer=json.loads(stdout);assert footer['terminal_artbeat_timing_diagnostic_complete'] is True
result_path=HERE/'results.json';result_ref=ref(result_path,footer['result_reference']['path'])
assert result_ref==footer['result_reference'] and result_ref['bytes']==692988 and result_ref['sha256']=='97359228123ebf23198419aa745c841f250d98d038162d27bf4acfe96d04ebd7'
result=decode(result_path);finite(result)
association=decode(ROOT/'.runtime/artbeat-timing-extent-diagnostic-dispatch-association.json')
assert guard['command']==association['child_argv']
limits=dict(deadline_seconds=600,process_tree_mib=3072,available_floor_mib=256,minimum_launch_mib=1536)
assert guard['limits']==limits
for key,bound,upper in [('elapsed_seconds',600,True),('peak_process_tree_rss_mib',3072,True),('minimum_sampled_available_memory_mib',256,False)]:
    v=guard[key];assert type(v) in (int,float) and math.isfinite(v) and v>=0 and (v<=bound if upper else v>=bound)
assert result['schema']=='artbeat-timing-diagnostic-result-v1' and result['status']=='diagnostic_complete'
assert result['phase']=='diagnostic' and result['case_id'] is None
assert result['new_forward_passes']==result['new_decoder_passes']==0
assert result['outcome_informed_not_held_out'] is True and result['provider_qualification']=='unknown'
runtime=decode(ROOT/'.runtime/timing-extent-runtime429-actual/runtime.json')
runtimeq=decode(ROOT/'.runtime/timing-extent-runtime429-independent-actual/QUALIFIED.json')
assert result['runtime_reference']==runtimeq['runtime']==association['runtime_reference']
assert result['selection_reference']==association['selection_reference']
assert result['protocol_reference']==runtime['diagnostic_protocol_reference']
selection=decode(ROOT/'.runtime/cloud-reports/artbeat-timing-diagnostic-extent-selection.json')
assert selection['phase']=='diagnostic' and selection['case_id'] is None
assert result['original_assessment_reference']==selection['assessment_outcome']['result_reference']
launch=decode(HERE/'launch.json');execution=launch['execution'];implementation=execution['implementation']
assert launch['launch_schema_version']=='1.0'
assert execution['memory_mib']==3072 and execution['available_floor_mib']==256
assert execution['policy_version']=='supervised-automatic-mix-v1'
for key in ('started_monotonic','deadline_monotonic','supervisor_pid','supervisor_birth'):assert execution[key]==guard['execution'][key]
assert execution['started_monotonic']==footer['original_started_monotonic']==6128.808269399
assert execution['deadline_monotonic']==footer['original_deadline_monotonic']==6728.808269399
assert execution['deadline_monotonic']-execution['started_monotonic']==600
assert type(execution['supervisor_pid']) is int and execution['supervisor_pid']>0
assert type(execution['supervisor_birth']) in (int,float) and execution['supervisor_birth']>0
sources={PREFIX+p.relative_to(ROOT).as_posix():ref(p)['sha256'] for p in (ROOT/'src/djai').rglob('*.py')}
assert len(sources)==114 and guard['source_hashes_at_launch']==sources
inventory=implementation['source_inventory'];assert len(inventory)==114
assert {r['path']:r['sha256'] for r in inventory}==sources
launch_root=PurePosixPath(launch['output_root']).parent
assert PurePosixPath(execution['worker_root'])==PurePosixPath(launch['output_root'])
assert all(PurePosixPath(r['archive_path']).is_relative_to(launch_root/'source-archive') for r in inventory)
assert PurePosixPath(result_ref['path']).is_relative_to(PurePosixPath(launch['output_root']))
launch_ref=ref(HERE/'launch.json',str(launch_root/'launch.json'))
admitted={r['path']:r for r in runtime['files']}
for key in ('controller',):
    assert sources[implementation[key+'_path']]==implementation[key+'_sha256']
for key in ('python','ffmpeg','ffprobe'):
    assert admitted[implementation[key+'_path']]['sha256']==implementation[key+'_sha256']

capacities_path=ROOT/'.runtime/artbeat-eight-capacity-actual/results.json'
capacity=decode(capacities_path)
assert ref(capacities_path,selection['capacity_outcome']['result_reference']['path'])==selection['capacity_outcome']['result_reference']
assessment_path=ROOT/'.runtime/artbeat-eight-assessment-actual/results.json'
assessment=decode(assessment_path)
assert ref(assessment_path,selection['assessment_outcome']['result_reference']['path'])==selection['assessment_outcome']['result_reference']
assert tuple(c['id'] for c in capacity['cases'])==tuple(c['id'] for c in assessment['cases'])==tuple(c['id'] for c in result['cases'])==IDS
assert len(result['observation_references'])==8
assert launch['paths']==[c['source_reference']['path'] for c in capacity['cases']]
assert execution['source_identities']==[dict(path=c['source_reference']['path'],sha256=c['source_reference']['sha256'],size=c['source_reference']['bytes']) for c in capacity['cases']]

case_records=[];observation_records=[]
for index,identity in enumerate(IDS):
    pqpath=ROOT/('.runtime/artbeat-eight-prediction-'+identity+'-actual/QUALIFIED.json');pq=decode(pqpath)
    assert pq['original_cloud_outcome_descriptor']==selection['prediction_outcomes'][index]
    predpath=ROOT/('.runtime/artbeat-eight-prediction-'+identity+'-actual/results.json');predresult=decode(predpath)
    assert ref(predpath,selection['prediction_outcomes'][index]['result_reference']['path'])==selection['prediction_outcomes'][index]['result_reference']
    assert len(predresult['cases'])==1 and predresult['case_id']==identity
    pred=predresult['cases'][0];cap=capacity['cases'][index];old=assessment['cases'][index];case=result['cases'][index]
    assert pred['id']==identity and pred['status']=='prediction_complete' and cap['status']=='capacity_complete'
    assert pred['native_clock']==cap['native_clock']==pq['checks']['native_clock']
    assert pred['source_reference']==cap['source_reference']==old['source_reference']==case['source_reference']
    assert old['prediction_reference']==pred['prediction_reference']
    assert pred['configuration']==pq['checks']['configuration']==dict(decoder='dbn',device='cpu',float16=False,fps=50,model='final0',torch_threads=4)
    assert pred['model_reference']==runtime['checkpoint_reference']
    assert admitted[pred['logits_reference']['path']]==pred['logits_reference']
    assert admitted[pred['prediction_reference']['path']]==pred['prediction_reference']
    obs_path=HERE/(identity+'-observation.json');obsref=ref(obs_path,result['observation_references'][index]['path'])
    assert obsref==result['observation_references'][index]
    assert PurePosixPath(obsref['path']).parent==PurePosixPath(result_ref['path']).parent
    obs=decode(obs_path);finite(obs)
    assert obs['id']==identity and obs['status']=='observation_complete'
    assert obs['new_forward_passes']==obs['new_decoder_passes']==0 and obs['provider_qualification']=='unknown'
    assert obs['source_reference']==cap['source_reference'] and obs['native_clock']==cap['native_clock']
    assert obs['original_logits_reference']==pred['logits_reference'] and obs['original_prediction_reference']==pred['prediction_reference']
    clock=obs['clock_observation'];assert clock['no_retiming'] is True and clock['original_input_pcm_equality']=='not_measured'
    assert clock['logit_count']==pq['checks']['logit_vectors']['beat_length']==pq['checks']['logit_vectors']['downbeat_length']
    assert clock['native_duration_seconds']==pq['checks']['prediction_events']['native_duration_seconds_exact']
    for name in ('native_duration_seconds','analysis_duration_seconds','analysis_minus_native_duration_seconds'):rational(clock[name])
    features=obs['features'];assert features['schema']=='artbeat-native-channel-diagnostic-features-v1'
    assert features['source_frames']==cap['native_clock']['frames'] and features['sample_rate_hz']==44100
    assert features['window_frames']==4096 and features['hop_frames']==882
    assert features['feature_centers_are_onsets'] is False and features['musical_qualification']=='unknown'
    assert len(features['channels'])==2 and all(channel['source_frames']==features['source_frames'] and channel['sample_rate_hz']==44100 and channel['window_frames']==4096 and channel['hop_frames']==882 for channel in features['channels'])
    assert all(len(channel['frames'])==len(features['frames']) for channel in features['channels'])
    assert [f['center_frame'] for f in features['frames']]==[f['center_frame'] for f in features['channels'][0]['frames']]==[f['center_frame'] for f in features['channels'][1]['frames']]
    assert len(obs['prediction_support'])==len(pred['beats_seconds'])==old['scores']['prediction_count']
    assert [s['event_index'] for s in obs['prediction_support']]==list(range(len(obs['prediction_support'])))
    assert all(s['time_seconds']==n['time_seconds'] for s,n in zip(obs['prediction_support'],case['events']['prediction_nearest']))
    assert all(s['provider_qualification']=='unknown' for s in obs['prediction_support'])
    assert set(obs['logit_peaks'])=={'beat_logits','downbeat_logits'}
    for table in obs['logit_peaks'].values():
        assert all(type(p['index']) is int and 0<=p['first']<=p['index']<=p['last']<clock['logit_count'] for p in table)
    events=case['events'];assert case['status']=='descriptive_original_coordinate_evidence'
    assert case['origin_or_phase_diagnosis']==case['provider_qualification']==events['origin_or_phase_diagnosis']==events['provider_qualification']=='unknown'
    assert events['original_scores']==old['scores'] and old['scores']['tolerance_seconds']=='7/100'
    assert events['reference_nearest_sign']=='reference_minus_prediction' and events['prediction_nearest_sign']=='prediction_minus_reference'
    nr,np=old['scores']['reference_count'],old['scores']['prediction_count']
    assert len(events['matches'])==old['scores']['true_positive']
    assert len(events['reference_nearest'])==len(events['reference_phase'])==len(case['reference_support'])==nr
    assert len(events['prediction_nearest'])==np
    assert len(events['reference_intervals'])==max(0,nr-1) and len(events['prediction_intervals'])==max(0,np-1)
    assert len(events['native_thirds'])==3
    for row in events['matches']:
        assert 0<=row['reference_index']<nr and 0<=row['prediction_index']<np;rational(row['residual_seconds'])
    assert len({row['reference_index'] for row in events['matches']})==len(events['matches'])
    assert len({row['prediction_index'] for row in events['matches']})==len(events['matches'])
    for key,count in [('reference_nearest',nr),('prediction_nearest',np)]:
        assert [row['index'] for row in events[key]]==list(range(count))
    assert all(s['provider_qualification']=='unknown' for s in case['reference_support'])
    observation_records.append(obsref)
    case_records.append(dict(id=identity,source_reference=cap['source_reference'],native_clock=cap['native_clock'],original_prediction_reference=pred['prediction_reference'],original_logits_reference=pred['logits_reference'],prediction_result=ref(predpath),prediction_qualification=ref(pqpath),clock_observation=clock,original_scores=old['scores'],original_scores_unchanged=True,
        structure=dict(prediction_count=np,reference_count=nr,matches=len(events['matches']),reference_feature_support=len(case['reference_support']),native_feature_rows=len(features['frames']),original_left_right_channels=2),origin_or_phase_diagnosis='unknown',provider_qualification='unknown'))

source_freeze_path=ROOT/'development/artbeat-timing-diagnostic-extent-candidate/implementation/SOURCE-EXTENT-FREEZE.json'
source_freeze=decode(source_freeze_path)
for row in source_freeze['owned']+source_freeze['external']:verify(row)
checks={}
for kind,count in [('source',412),('input',2)]:
    for phase in ('preflight','postflight'):
        p=ROOT/('.runtime/timing-extent-diagnostic-'+kind+'-'+phase+'.txt');value=decode(p)
        assert value['checked']==count and value['errors']==[]
        checks[kind+'_'+phase]=dict(literal=ref(p),reported=value,parent_observed_exit0=True)
for p,raw in buffers.items():assert stamp(p)==ledger[p] and p.read_bytes()==raw
record=dict(schema='timing-extent-fixed-eight-diagnostic-independent-qualification-v1',status='qualified_actual_fixed_eight_descriptive_diagnostic_software_completion_not_music_acceptance',
    guard_id=GUARD,original_guard_records={name:ref(guard_dir/name) for name in ('result.json','stdout.txt','stderr.txt')},
    result_reference=result_ref,launch_reference=launch_ref,footer=footer,original_execution=guard['execution'],limits=limits,
    elapsed_seconds=guard['elapsed_seconds'],peak_process_tree_rss_mib=guard['peak_process_tree_rss_mib'],minimum_sampled_available_memory_mib=guard['minimum_sampled_available_memory_mib'],
    exact_case_ids=list(IDS),completed_cases=8,observations=observation_records,cases=case_records,
    runtime_reference=result['runtime_reference'],runtime_qualification=ref(ROOT/'.runtime/timing-extent-runtime429-independent-actual/QUALIFIED.json'),source_freeze=ref(source_freeze_path),source_members=114,test_members=125,
    original_capacity_metadata=ref(capacities_path),original_assessment_metadata=ref(assessment_path),prepost_checks=checks,
    barrier_evidence='All eight byte-bound reference-free observations returned in exact order; completed result+terminal footer under admitted collect_before_reference enforce publication/full before_reference barrier before any read_reference callback. No independent CSV-read timestamp trace or local reconstruction of order claimed.',
    terminal_evidence='Returned results.json ref and successful terminal stdout/guard bind executed publish_complete proof-before-full terminal/pure seal/original ownership, then bootstrap final proof and original deadline; independent Linux archive/physical observations attributed to successful admitted code and parent pre/post, not Windows local restat.',
    new_forward_passes=0,new_beat_or_dbn_decoder_passes=0,
    native_audio_decoding='Actual observe decodes every original native stereo source for spectral features; zero new_decoder_passes denotes beat/DBN decoding only, not zero audio decoding.',
    no_retiming=True,original_input_pcm_equality='not_measured',scores='All eight recorded original publisher-agreement scores identical at original7/100 tolerance, no local rescore.',
    outcome_informed_not_held_out=True,publisher_csv_derivation_and_origin='unknown',origin_or_phase_diagnosis='unknown',provider_qualification='unknown',
    parent_execution_attribution='Parent reports PTY8902 CLOSED0 and original cloud pre/post actual0 plus literal metadata collection; reviewer made no cloud calls.',
    local_original_meaningful_stamps_buffers_pre_post=True,
    review_actions='Local stdlib JSON/hash and recorded-field/structure checks only. No scorer/features recomputation, project imports/tests, original media/logit arrays/CSV/model bodies, cloud or Git mutation.',
    remaining='No clock shift/correction, beat-unit/bar/phrase/no-intro qualification, natural-vocal acceptance, automatic provider activation or full-engine completion follows from this diagnostic.')
out=Path(__file__).with_name('QUALIFIED.json')
with out.open('xb') as stream:stream.write((json.dumps(record,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
