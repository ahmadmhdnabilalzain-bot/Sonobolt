"""Independent original four-render success qualification; metadata only."""
import base64
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import stat
import xml.etree.ElementTree as ET
import zipfile
R=Path('C:/Users/Opera/Projects/DJAI');H=R/'.runtime/prepared-mix-connected-union-independent'
O=R/'.runtime/prepared-mix-render-recovery-preparation/module-binding-four-successor'
C=R/'.runtime/prepared-mix-render4-stream-actual-1236fdd6279745889e5d7a56ab7e64f7'
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(v):return sha(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':sha(b)}
def check(row):assert ref(R/row['path'])==row,row
def j(b):return json.loads(b)
def get(name):return j(bodies[name])
raw=(C/'SSH.stdout.txt').read_bytes();packed=(C/'ORIGINAL-METADATA.zip').read_bytes()
assert (len(raw),sha(raw))==(929637,'d9aa894ad905b50806f9d70560df73cff2264a88559a9efe240788263f5ef6a8')
assert (len(packed),sha(packed))==(697050,'2afa688e489b64b997bc76f52b7166e1b0137a6ce82497292709b1f43d2349f2')
lines=raw.decode('utf-8-sig').splitlines()
assert lines[0]=='PREPARED_MIX_RENDER_FOUR_METADATA_BEGIN '+str(len(packed))+' '+sha(packed)
assert lines[-1]=='PREPARED_MIX_RENDER_FOUR_METADATA_END '+str(len(packed))+' '+sha(packed)
assert sum(x.startswith('PREPARED_MIX_RENDER_FOUR_METADATA_BEGIN ') for x in lines)==1
assert sum(x.startswith('PREPARED_MIX_RENDER_FOUR_METADATA_END ') for x in lines)==1
assert base64.b64decode(''.join(lines[1:-1]),validate=True)==packed and (C/'SSH.EXIT.txt').read_text().strip()=='0'
with zipfile.ZipFile(io.BytesIO(packed)) as z:
    names=z.namelist();infos=z.infolist()
    assert len(names)==len(set(names))==38 and z.testzip() is None
    assert all(not i.is_dir() and not i.flag_bits&1 and i.file_size<=4*1024**2 and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) for i in infos)
    assert sum(i.file_size for i in infos)<=32*1024**2
    bodies={name:z.read(name) for name in names}
    for name,b in bodies.items():assert (C/'metadata'/name).read_bytes()==b
collection=get('COLLECTION.json');records=collection['original_records']
assert len(records)==37 and {row['archive_member'] for row in records}==set(names)-{'COLLECTION.json'}
assert len({row['original_reference']['path'] for row in records})==37
for row in records:
    b=bodies[row['archive_member']];r=row['original_reference'];physical=row['original_physical']
    assert (len(b),sha(b))==(r['bytes'],r['sha256']) and physical[4]==r['bytes'] and physical[3]==1 and stat.S_ISREG(physical[2])
p=j((O/'SOURCE-PROPOSAL.json').read_bytes())
for key in ('operator','source_archive','source_freeze','command_manifest'):check(p[key])
plan=get('COMMAND-MANIFEST.json');dispatch=get('operator/DISPATCH.json');terminal=get('operator/TERMINAL.json');runtime=get('operator/RUNTIME.json');guard=get('guard/result.json')
assert bodies['COMMAND-MANIFEST.json']==(R/p['command_manifest']['path']).read_bytes()
assert dispatch['command']==plan['guard_argv'] and guard['command']==plan['child_argv']
assert guard['limits']==dispatch['limits']==plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert guard['status']=='complete' and guard['returncode']==terminal['returncode']==collection['operator_returncode']==0 and guard['source_inventory_unchanged'] is True
assert collection['guard_status_as_recorded']=='complete' and collection['guard_returncode_as_recorded']==0
assert terminal['status']=='closed_guard_returned'
post={'canonical_external_rows':295,'candidate_rows':159,'canonical_source_count':116,'canonical_test_count':126,'canonical_script_count':53,'candidate_source_count':142,'errors':[]}
assert collection['source_postflight']==terminal['source_postflight']==post
assert runtime['boot_id']==dispatch['boot_id']==plan['boot_id_required']=='1c890479-4686-4cb8-974c-130a193a7898'
assert runtime['model_calls']==plan['maximum_optional_model_calls']==0
assert collection['counts_not_inferred'] is True and collection['qualification_claimed'] is False and collection['media_or_model_bodies_collected'] is False
for key in ('stdout','stderr'):assert sha(bodies['guard/'+key+'.txt'])==guard[key+'_sha256']
for k,lo,hi in [('elapsed_seconds',0,600),('peak_process_tree_rss_mib',0,3072),('minimum_sampled_available_memory_mib',256,float('inf'))]:
    v=guard[k];assert type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi
cases=list(ET.fromstring(bodies['tests.xml']).iter('testcase'))
ids=[{'classname':c.attrib['classname'],'name':c.attrib['name']} for c in cases]
assert ids==plan['expected_cases']==p['expected_cases'] and len(ids)==4
assert all(not any(c.find(t) is not None for t in ('failure','error','skipped')) for c in cases)
assert '4 passed' in bodies['guard/stdout.txt'].decode('utf-8')
jobs=[]
for i,bars in enumerate((5,5,6,7)):
    prefix='jobs/'+str(i)+'/'
    core=get(prefix+'result.json');request=get(prefix+'request.json');prepared=core['prepared_entry_policy'];contract=prepared['planning'];clock=contract['program'];render=prepared['rendered']
    assert core['status']=='complete' and core['stage']=='complete' and core['production_activation'] is False
    assert core['qualification']=='application_calibrated_natural_estimate'
    assert prepared['status']==render['status']=='complete_natural_set' and prepared['completed_analyses']==prepared['prepared_entry_count']==core['completed_analyses']==3
    assert request['target_frames']==clock['target_frames']==render['frames']==75*44100 and render['sample_rate_hz']==44100 and render['channels']==2
    admitted_clock={**clock,'status':'planned_natural_contract','retained_dependencies':contract['retained_dependencies']}
    assert render['bytes']==26460088 and render['clock_sha256']==digest(admitted_clock)
    assert core['render']['output_sha256']==core['render']['sha256']==render['sha256'] and core['render']['path']==render['path']
    assert sha(bodies[prefix+'prepared/natural-result.json'])==prepared['result_reference']['sha256']
    assert get(prefix+'prepared/natural-result.json')=={k:v for k,v in prepared.items() if k!='result_reference'}
    reports=[]
    for k,canonical in enumerate(core['execution']['canonical_maps']):
        b=bodies[prefix+'map-'+str(k)+'.json'];report=j(b);reports.append(report)
        assert sha(b)==canonical['sha256'] and digest(report)==canonical['semantic_sha256']
        assert report['source']['sha256']==request['tracks'][k]['source_sha256']==core['automatic_analysis'][k]['closure']['source_sha256']
    assert len(reports)==len(core['automatic_analysis'])==len(core['map_paths'])==3
    entries=contract['source_entries'];uploaded=[t['track_id'] for t in request['tracks']]
    assert [entry['track_id'] for entry in entries]==uploaded
    for entry,track,report in zip(entries,request['tracks'],reports):
        assert entry['source_reference']=={key:track['source_'+key] for key in ('path','bytes','sha256')}
        assert entry['report_semantic_sha256']==digest(report) and len(entry['canonical_boundary_frames'])==9
        assert entry['prepared_asset_frames']==entry['canonical_boundary_frames'][-1]-entry['canonical_boundary_frames'][0]
    ordered=[e['track_id'] for e in sorted(entries,key=lambda e:(Fraction(*e['native_bpm_rational']),e['track_id']))]
    assert clock['ordered_track_ids']==ordered and clock['ordering_policy']=='ascending_exact_native_tempo_then_track_identity_v1'
    originals=[e for e in clock['prepared_events'] if e['asset_kind']=='original'];copies=[e for e in clock['prepared_events'] if e['asset_kind']=='generated_intro']
    assert [e['logical_track_id'] for e in originals]==ordered and [e['logical_track_id'] for e in copies]==ordered[1:]
    assert len(originals)==3 and len(copies)==2 and len(render['assets'])==5 and len(clock['transitions'])==2
    by_id={e['track_id']:e for e in entries}
    for event,asset in zip(clock['prepared_events'],render['assets']):
        assert asset['status']=='complete' and asset['returncode']==0 and asset['event']==event and asset['frames']==event['output_end_frame']-event['output_start_frame']
        assert asset['channels']==(6 if event['asset_kind']=='generated_intro' else 2) and asset['sample_rate_hz']==44100
        expected=by_id[event['logical_track_id']]['canonical_source_reference' if event['asset_kind']=='original' else 'prepared_asset_reference']
        assert event['source_reference']==expected
    assert all(a['output_end_frame']==b['output_start_frame'] for a,b in zip(originals,originals[1:]))
    for index,edge in enumerate(clock['transitions']):
        assert edge['incoming_intro_bars']==bars
        assert (edge['outgoing_track_id'],edge['incoming_track_id'])==tuple(ordered[index:index+2])
        common=Fraction(*edge['common_bpm_rational'])
        expected=[edge['output_start_frame']+round(Fraction(k*60*44100)/common) for k in range(4*bars+1)]
        assert edge['shared_beat_frames']==expected and edge['shared_bar_frames']==expected[::4]
        assert originals[index+1]['output_start_frame']==edge['output_end_frame'] and originals[index+1]['phase_regions'][0]['phase']=='return'
    assert render['controls']['incoming_bass_gain']=='smoothstep(progress)' and render['controls']['outgoing_low_relative_gain']=='1-smoothstep(progress)'
    assert render['controls']['outgoing_full_gain']=='1-progress' and render['controls']['one_final_gain'] is True
    assert 0<render['global_constant_attenuation']<=1
    peak=render['true_peak_published'];assert peak['true_peak_status']=='measured' and peak['true_peak_dbfs']<=-1
    jobs.append({'member':prefix+'result.json','status':'complete','completed_analyses':3,'output_frames':render['frames'],'sample_rate_hz':44100,'channels':2,
        'output_sha256':render['sha256'],'output_bytes':render['bytes'],'overlap_bars':bars,'uploaded_ids':uploaded,'ordered_ids':ordered,
        'original_occurrences':3,'copied_occurrences':2,'backend_assets_completed':5,'common_tempos':[e['common_bpm_rational'] for e in clock['transitions']],
        'true_peak_dbfs':peak['true_peak_dbfs'],'global_gain':render['global_constant_attenuation']})
order=get('jobs/1/ORDER-CONNECTED-PCM-OBSERVATION.json');order_result=get('jobs/1/ORDER-CONNECTED-RESULT.json')
assert order_result['status']=='complete' and order_result['render']==get('jobs/1/result.json')['render']['path']
assert order['upload_tempos']==[94,90,92] and order['render_tempos']==[90,92,94] and order['ordered_track_ids']==jobs[1]['ordered_ids']
assert order['frame_count']==75*44100 and order['sample_rate_hz']==44100 and order['natural_calibration_or_product_acceptance'] is False
for edge in order['edges']:
    assert len(edge['bass_handoff_records'])==4
    for row in edge['bass_handoff_records']:
        lo,hi=row['required_smoothstep_bounds'];linear_lo,linear_hi=row['linear_counterfactual_bounds']
        assert row['prepared_bass_amplitude']>.001 and lo<=row['observed_ratio']<=hi and row['bands_disjoint'] is True
        assert hi<linear_lo or linear_hi<lo
with zipfile.ZipFile(R/p['source_archive']['path']) as z:
    assert len(z.namelist())==161 and z.testzip() is None and z.read('COMMAND-MANIFEST.json')==bodies['COMMAND-MANIFEST.json']
    freeze=j(z.read('SOURCE-FREEZE.json'))
    for row in freeze['owned_files']:
        check(row);name=row['path'].split('/packet/',1)[1];assert z.read(name)==(R/row['path']).read_bytes()
    for row in freeze['canonical_external_files']:check(row)
    flat={'/workspaces/djai-engine/'+r['path']:r['sha256'] for r in freeze['canonical_external_files'] if Path(r['path']).parent==Path('src/djai')}
    assert guard['source_hashes_at_launch']==flat
report={'schema':'prepared-mix-render-four-actual-independent-v1','status':'qualified_controlled_render_success',
    'original_archive':{'bytes':len(packed),'sha256':sha(packed),'members':38,'original_records':37},
    'raw_capture':{'bytes':len(raw),'sha256':sha(raw),'unique_complete_frame':True,'ssh_returncode':0},
    'outcomes':{'PASS':4,'FAIL':0,'ERROR':0,'SKIP':0},'exact_cases_in_original_order':ids,
    'guard':{k:guard.get(k) for k in ('status','returncode','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','source_inventory_unchanged','limits')},
    'source_join':{'operator':p['operator'],'source_archive':p['source_archive'],'freeze':p['source_freeze'],'all_454_local_held_bodies_rechecked':True,
        'candidate_rows':159,'candidate_python':142,'canonical_rows':295,'flat_guard_launch_hashes_exact':True,'operator_terminal_postflight_errors':[]},
    'completed_core_jobs':jobs,'shuffled_bass_observation':order,
    'qualified_scope':['Four genuine three-source create_mix/full baseline analysis/packing/timemap/shared-PCM completions produced exact75-second masters. Explicit fake catalogue/producer provide constructed role/geometry observations; no real optional model inference.',
        'Passed exact source assertions exercise all complete eight-bar six-channel instrumental entries, copied-instrumental carrier ownership, outgoing voice/incoming voice exclusion during transition, one original voice owner, adjacent common-tempo grids and return phases for5/6/7bars.',
        'Shuffled upload94/90/92 keeps original upload report/closure order while actual originals90/92/94 retain correct source-owned copied intros. Eight fixed final-PCM bass ratios satisfy inherited smoothstep bounds and disjoint linear counterfactual bands.',
        'Twenty backend assets returncode0 and original numerical guard/pytest process return0; recorded resource samples stay within original grant. Whole uploaded source/report identities remain retained; no claim that every full song is played.'],
    'unverified':['Waveform checks were executed in the original passing cases; reviewer rechecked metadata/source/XML without reading audio or rerunning numerical analysis.',
        'Declared shared beat grids and timemap execution do not establish learned meter/unit/beat-phase truth or global DJ quality. Synthetic carrier/no-effect vocals do not establish arbitrary singing/Arabic/real stem residual quality.',
        'Observed subprocess return/resource monitoring does not prove universal descendant containment or public MixController cleanup on Windows.',
        'No normalized source producer adoption/frontend origin/inverse qualification, real-music catalogue calibration, full fresh regression, Windows customer workflow or exact-head CI readiness.',
        'Earlier106+7passing controls remain separate historical snapshots and were not rerun under this exact four-case source.'],
    'merge_clearance':False,'engine_ready':False}
for row in freeze['owned_files']+freeze['canonical_external_files']:check(row)
assert (C/'SSH.stdout.txt').read_bytes()==raw and (C/'ORIGINAL-METADATA.zip').read_bytes()==packed
out=H/'RENDER-FOUR-QUALIFIED.json'
with out.open('xb') as f:f.write((json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'receipt':ref(out),'outcomes':report['outcomes'],'guard':report['guard']},sort_keys=True))
