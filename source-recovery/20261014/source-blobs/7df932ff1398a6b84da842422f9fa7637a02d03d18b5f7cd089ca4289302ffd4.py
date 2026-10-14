"""Independent retained render JSON/text qualification, no target/audio imports."""
import hashlib
import json
from pathlib import Path, PurePosixPath

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
BASE=ROOT/'.runtime/three-song-second-chorus-demo/evidence-render1'
REMOTE=PurePosixPath('/tmp/djai-three-song-demo-20261013')
OUT=ROOT/'.runtime/three-song-second-chorus-demo/analysis_driver/review'


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def local(ref):
    return BASE/Path(*PurePosixPath(ref['path']).relative_to(REMOTE).parts)


def bound(ref,decode=False):
    body=local(ref).read_bytes()
    assert len(body)==ref['bytes'] and hashlib.sha256(body).hexdigest()==ref['sha256']
    return json.loads(body) if decode else body


result_path=BASE/'demo/run-v1/result.json';result_body=result_path.read_bytes()
assert hashlib.sha256(result_body).hexdigest()=='43469f764fa3861f1d45d37d2df816343fa0388279ba13f9af576251adc9fd19'
result=json.loads(result_body)
plan=json.loads((BASE/'demo/run-v1/plan.json').read_bytes())
assert result['status']=='complete_experimental_estimated_demo' and result['production_activation'] is False
assert result['chorus_instruction_verified'] is False and result['phase_pitch_quality_verified'] is False
assert result['clock_sha256']==digest(plan)
assert result['frames']==plan['target_frames']==result['actual_render_checks']['actual_frames']==20055146
assert result['actual_render_checks']['finite_full_output'] is True and result['actual_render_checks']['actual_sample_peak']<1
assert (result['sample_rate_hz'],result['channels'])==(44100,2)
assert result['true_peak_published']['true_peak_dbfs']==-1.1
assert result['true_peak_published']['integrated_lufs']==-14.3
assert 0<result['global_constant_attenuation']<=1
events=plan['prepared_events'];assert len(events)==len(result['assets'])==6
originals=[e for e in events if e['asset_kind']=='original']
assert len(originals)==3 and len({e['logical_track_id'] for e in originals})==3
assert all(e['original_source_start_frame']==0 for e in originals)
assert all(b['output_start_frame']>=a['output_end_frame'] for a,b in zip(originals,originals[1:]))
assert len(plan['inter_song_transitions'])==2 and all(e['bars']==4 for e in plan['inter_song_transitions'])
assert plan['transitions'][0]['bars']==8 and plan['transitions'][-1]['bars']==4
assert plan['transitions'][-1]['output_end_frame']==result['frames']
assets=[]
for event,asset in zip(events,result['assets']):
    assert event==asset['event'] and asset['status']=='complete' and asset['returncode']==0
    assert asset['frames']==event['output_end_frame']-event['output_start_frame']
    assert asset['channels']==(6 if event['asset_kind']=='generated_intro' else 2)
    assert asset['tail_correction_frames']==0 and asset['native_frame_summary']['error_frames']==0
    assert asset['raw_output_frames']==asset['frames']==asset['native_frame_summary']['output_frames']
    assert asset['executed_anchor_evidence']['status']=='unknown'
    assert '-M' in asset['command'] and asset['command'][asset['command'].index('-p')+1]=='0'
    knots=event['source_to_output_keyframes']
    relative=[(k['source_frame']-knots[0]['source_frame'],k['output_frame']-event['output_start_frame']) for k in knots]
    mapping=bound(asset['timemap_reference']).decode('ascii')
    assert mapping==''.join(str(s)+' '+str(o)+'\n' for s,o in relative[1:])
    assert all(a[0]<b[0] and a[1]<b[1] for a,b in zip(relative,relative[1:]))
    bound(asset['stdout_reference']);bound(asset['stderr_reference'])
    assets.append({'event_id':event['event_id'],'frames':asset['frames'],'native_returncode':0,
                   'tail_correction_frames':0,'source_to_timemap_matches':True,'executed_anchor_evidence':'unknown'})
cue_rows=[]
for ref,track_event,handoff in zip(result['frozen_cue_references'],originals,plan['intro_body_handoffs']):
    cue=bound(ref,True)
    semantic=dict(cue);claimed=semantic.pop('result_semantic_sha256');assert digest(semantic)==claimed
    assert cue['canonical_source_reference']==track_event['original_source_reference']
    assert handoff['body_output_start_frame']==track_event['output_start_frame']
    assert handoff['first_original_predicted_downbeat_output_frame']==handoff['intro_output_end_frame']
    assert handoff['executed_phase_verified'] is False
    edge=next(e for e in plan['transitions'] if e['outgoing_track_id']==track_event['logical_track_id'])
    assert edge['protected_second_chorus_end_frame']==cue['second_chorus_estimate']['protected_end_frame']
    assert edge['actual_selected_source_transition_start_frame']==cue['transition']['start_frame']
    assert edge['actual_selected_source_transition_start_frame']>=cue['second_chorus_estimate']['protected_end_frame']
    cue_rows.append({'track':track_event['logical_track_id'],'protected_endpoint_seconds':edge['protected_second_chorus_end_frame']/44100,
                     'selected_source_transition_seconds':edge['actual_selected_source_transition_start_frame']/44100,
                     'body_output_start_frame':track_event['output_start_frame'],'body_output_end_frame':track_event['output_end_frame'],
                     'source_frame_zero_preserved':True,'no_other_original_body_overlaps':True})
assert len(result['copied_eight_bar_windows'])==3
for window in result['copied_eight_bar_windows']:
    value=dict(window);claimed=value.pop('window_sha256');assert digest(value)==claimed
    assert len(window['source_beat_frames'])==33 and window['bar_beat_indices']==list(range(0,33,4))
    track=next(c for c in result['frozen_cue_references'] if bound(c,True)['canonical_source_reference']==window['source_reference'])
    cue=bound(track,True);beats=cue['beat_frames'];start=beats.index(window['source_start_frame'])
    assert beats[start:start+33]==window['source_beat_frames']
    assert [b for b in cue['bar_beat_indices'] if start<=b<=start+32]==list(range(start,start+33,4))
    assert window['interval_cv']<=.10 and window['actual_drum_rms']>1e-5
edits=[]
assert len(result['modified_tracks'])==3
for track,event,window,edit in zip(cue_rows,originals,result['copied_eight_bar_windows'],result['modified_tracks']):
    assert edit['status']=='complete_experimental_native_intro_edit' and edit['production_activation'] is False
    original=next(a for a in edit['assets'] if a['event']['asset_kind']=='original')
    intro=next(a for a in edit['assets'] if a['event']['asset_kind']=='generated_intro')
    assert original['event']['original_source_start_frame']==0
    assert original['event']['original_source_end_frame']==event['original_source_reference']['frames']
    assert original['frames']==event['original_source_reference']['frames']
    assert intro['frames']==window['source_end_frame']-window['source_start_frame']
    assert edit['frames']==original['event']['output_end_frame']==edit['actual_render_checks']['actual_frames']
    assert edit['actual_render_checks']['finite_full_output'] is True and edit['actual_render_checks']['actual_sample_peak']<1
    assert edit['true_peak_published']['true_peak_dbfs']==-1.1
    edits.append({'track':track['track'],'frames':edit['frames'],'duration_seconds':edit['frames']/44100,
                  'full_original_body_frames':original['frames'],'native_eight_bar_prefix_frames':intro['frames'],
                  'true_peak_dbfs':edit['true_peak_published']['true_peak_dbfs']})
metadata_count=0;media_count=0;outside_count=0
for proof in result['retained_dependencies']:
    try:path=local(proof)
    except ValueError:outside_count+=1;continue
    if path.is_file():bound(proof);metadata_count+=1
    else:media_count+=1
guards=[]
for path in (BASE/'.runtime').rglob('result.json'):
    guard=json.loads(path.read_bytes())
    if '/tmp/djai-three-song-demo-20261013/render_driver_v3/operator/run_demo_stage.py' in guard.get('command',[]):
        guards.append((path,guard))
assert len(guards)==1
guard_path,guard=guards[0]
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
assert guard['limits']['deadline_seconds']==600 and guard['limits']['process_tree_mib']==3072
assert 0<guard['elapsed_seconds']<=600 and guard['peak_process_tree_rss_mib']<=3072
backend=result['backend_capability_observation']
assert (backend['version_returncode'],backend['help_returncode'])==(0,2)
receipt={'status':'QUALIFIED_ACTUAL_RENDER_METADATA_EXPERIMENTAL_SCOPE',
         'original_result':{'path':str(result_path.relative_to(ROOT)),'bytes':len(result_body),'sha256':hashlib.sha256(result_body).hexdigest()},
         'mix':{'frames':result['frames'],'duration_seconds':result['frames']/44100,'bytes':result['bytes'],'sha256':result['sha256'],
                 'true_peak_dbfs':-1.1,'integrated_lufs':-14.3,'global_constant_attenuation':result['global_constant_attenuation']},
         'guard':{'path':str(guard_path.relative_to(ROOT)),'status':guard['status'],'returncode':0,
                   'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib']},
         'assets':assets,'tracks':cue_rows,'native_edits':edits,
         'retained_dependency_scope':{'saved_metadata_rehashed':metadata_count,'media_references_not_locally_rehashed':media_count,'outside_base_source_tool_references_not_locally_rehashed':outside_count},
         'checks':'Exact original result SHA/clock digest, six genuine native return0/timemap/zero-correction joins, three full native edits, three genuine eight-bar windows, protected chorus endpoints, nonoverlapping original bodies and completed bounded guard passed.',
         'reviewer_audio_model_target_or_cloud_execution':0,
         'unverified':['Local WAV SHA/header/sample verification until root finishes media copy','Executed transient/pitch phase and perceptual quality','Isolated intro residual vocals pending actual CNN6/Turbo QA','Full engine/general semantic accuracy/CI/merge readiness']}
destination=OUT/'ACTUAL-RENDER-QUALIFIED.json';destination.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
data=destination.read_bytes();print(json.dumps({'path':str(destination),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'mix':receipt['mix'],'guard':receipt['guard'],'native_edits':edits}))
