"""Qualify original110 failed run from preserved metadata only."""
from collections import Counter
import base64
import hashlib
import io
import json
import math
from pathlib import Path
import re
import stat
import xml.etree.ElementTree as ET
import zipfile

R=Path('C:/Users/Opera/Projects/DJAI')
O=R/'.runtime/prepared-mix-connected-union-preparation'
H=R/'.runtime/prepared-mix-connected-union-independent'
C=R/'.runtime/prepared-mix-connected110-stream-actual-9c848a203985436588c8700e8f371ed7'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(path):
    b=path.read_bytes();return {'path':path.relative_to(R).as_posix(),'bytes':len(b),'sha256':sha(b)}
def check(row):
    assert ref(R/row['path'])==row,row
def j(b):return json.loads(b)
def get(name):return j(bodies[name])

raw=(C/'SSH.stdout.txt').read_bytes();packed=(C/'ORIGINAL-METADATA.zip').read_bytes()
assert (len(raw),sha(raw))==(364404,'dfea4294a2b3672f36dab496ab85498ee3b02a9ab5842fde736d690a7a86530e')
assert (len(packed),sha(packed))==(273127,'2ed1870fe9790c7f01cab26bed0a2422bf632e47ec8f4f69e9efa5d8323639d7')
lines=raw.decode('utf-8-sig').splitlines()
assert lines[0]=='PREPARED_MIX_CONNECTED_110_METADATA_BEGIN '+str(len(packed))+' '+sha(packed)
assert lines[-1]=='PREPARED_MIX_CONNECTED_110_METADATA_END '+str(len(packed))+' '+sha(packed)
assert sum(line.startswith('PREPARED_MIX_CONNECTED_110_METADATA_BEGIN ') for line in lines)==1
assert sum(line.startswith('PREPARED_MIX_CONNECTED_110_METADATA_END ') for line in lines)==1
assert base64.b64decode(''.join(lines[1:-1]),validate=True)==packed
assert (C/'SSH.EXIT.txt').read_text().strip()=='1'
with zipfile.ZipFile(io.BytesIO(packed)) as z:
    infos=z.infolist();names=z.namelist()
    assert len(names)==len(set(names))<=96 and z.testzip() is None
    assert sum(i.file_size for i in infos)<=32*1024**2
    assert all(not i.is_dir() and not i.flag_bits&1 and i.file_size<=4*1024**2 and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) for i in infos)
    bodies={name:z.read(name) for name in names}
    for name,body in bodies.items():assert (C/'metadata'/name).read_bytes()==body
collection=get('COLLECTION.json');records=collection['original_records']
assert collection['schema']=='prepared-mix-connected-110-original-metadata-stream-v1'
assert len(records)==len(names)-1 and {r['archive_member'] for r in records}==set(names)-{'COLLECTION.json'}
assert len({r['original_reference']['path'] for r in records})==len(records)
for row in records:
    b=bodies[row['archive_member']];original=row['original_reference'];physical=row['original_physical']
    assert (len(b),sha(b))==(original['bytes'],original['sha256'])
    assert physical[4]==original['bytes'] and physical[3]==1 and stat.S_ISREG(physical[2])

p=j((O/'SOURCE-PROPOSAL.json').read_bytes())
for key in ('operator','source_archive','source_freeze','command_manifest'):check(p[key])
plan=get('COMMAND-MANIFEST.json')
assert bodies['COMMAND-MANIFEST.json']==(R/p['command_manifest']['path']).read_bytes()
assert plan['expected_cases']==p['expected_cases'] and len(plan['expected_cases'])==110
dispatch=get('operator/DISPATCH.json');terminal=get('operator/TERMINAL.json');guard=get('guard/result.json');runtime=get('operator/RUNTIME.json')
assert dispatch['command']==plan['guard_argv'] and guard['command']==plan['child_argv']
assert guard['limits']==dispatch['limits']==plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert guard['status']=='failed' and guard['returncode']==terminal['returncode']==collection['operator_returncode']==1
assert guard['error']=='ValueError: Check command failed; retained stdout/stderr contain diagnostics.'
assert terminal['status']=='closed_guard_returned'
post={'canonical_external_rows':295,'candidate_rows':158,'canonical_source_count':116,'canonical_test_count':126,'canonical_script_count':53,'candidate_source_count':142,'errors':[]}
assert collection['source_postflight']==terminal['source_postflight']==post
assert runtime['boot_id']==dispatch['boot_id']==plan['boot_id_required']=='1c890479-4686-4cb8-974c-130a193a7898'
assert runtime['model_calls']==plan['maximum_optional_model_calls']==0
assert collection['guard_status_as_recorded']=='failed' and collection['guard_returncode_as_recorded']==1
assert collection['counts_not_inferred'] is True and collection['qualification_claimed'] is False and collection['media_or_model_bodies_collected'] is False
for key,low,high in [('elapsed_seconds',0,600),('peak_process_tree_rss_mib',0,3072),('minimum_sampled_available_memory_mib',256,float('inf'))]:
    v=guard[key];assert type(v) in (int,float) and math.isfinite(v) and low<=v<=high

root=ET.fromstring(bodies['tests.xml']);cases=list(root.iter('testcase'))
ids=[{'classname':c.attrib['classname'],'name':c.attrib['name']} for c in cases]
assert ids==plan['expected_cases'] and len({tuple(r.values()) for r in ids})==110
counts=Counter();groups={};failed=[]
for case,identity in zip(cases,ids):
    tags=[tag for tag in ('failure','error','skipped') if case.find(tag) is not None]
    assert len(tags)<=1
    outcome={'failure':'FAIL','error':'ERROR','skipped':'SKIP'}.get(tags[0] if tags else '', 'PASS')
    counts[outcome]+=1
    groups.setdefault(identity['classname'],Counter())[outcome]+=1
    if outcome!='PASS':failed.append({**identity,'outcome':outcome,'failure_text':case.find(tags[0]).text})
assert dict(counts)=={'PASS':106,'FAIL':4}
assert [f['classname'] for f in failed]==['tests.test_natural_execution']*3+['tests.test_natural_order_connected']
assert all('Original prepared-set semantic authority changed.' in f['failure_text'] for f in failed)
assert '4 failed, 106 passed' in bodies['guard/stdout.txt'].decode('utf-8')
assert not any(v.get('ERROR') or v.get('SKIP') for v in groups.values())

jobs=[]
for i in range(5):
    prefix='jobs/'+str(i)+'/'
    core=get(prefix+'result.json');request=get(prefix+'request.json')
    assert core['manifest_path']==core['output_directory']+'/result.json'
    assert len(core['map_paths'])==len(core['automatic_analysis'])==core['completed_analyses']
    assert core['request_path']==core['output_directory']+'/request.json'
    for k,canonical in enumerate(core['execution']['canonical_maps']):
        assert sha(bodies[prefix+'map-'+str(k)+'.json'])==canonical['sha256']
        report=get(prefix+'map-'+str(k)+'.json')
        assert report['source']['sha256']==request['tracks'][k]['source_sha256']==core['automatic_analysis'][k]['closure']['source_sha256']
    if i<4:
        assert core['status']=='failed' and core['completed_analyses']==3 and core['failed_at_stage']=='planning'
        assert core['error']=={'type':'ValueError','message':'Original prepared-set semantic authority changed.'}
        assert core['execution']['planning'] is None and core.get('render') is None
        assert not any(n.startswith(prefix+'prepared/') for n in bodies)
    else:
        assert core['status']=='unsupported' and core['completed_analyses']==2
        assert 'test_q9_genuine_create_mix_ret0' in core['output_directory']
        assert sha(bodies[prefix+'planning.json'])==core['execution']['planning']['sha256']
        refusal=get(prefix+'prepared/unsupported.json')
        assert refusal['status']=='unsupported' and refusal['purpose']=='internal_technical_compatibility_fixture'
        assert refusal['natural_acceptance'] is False and refusal['production_activation'] is False and core.get('render') is None
    jobs.append({'member':prefix+'result.json','status':core['status'],'completed_analyses':core['completed_analyses'],
        'failed_at_stage':core.get('failed_at_stage'),'error':core.get('error'),'original_output_directory':core['output_directory'],
        'planning_published':prefix+'planning.json' in bodies,'render_published':core.get('render') is not None})
order=get('jobs/1/ORDER-CONNECTED-RESULT.json')
assert order['status']=='failed' and order['error']==jobs[1]['error'] and order['render'] is None
assert not any(n.endswith('ORDER-CONNECTED-PCM-OBSERVATION.json') for n in bodies)
decoder=[]
for i in range(6):
    name='decoder/'+str(i)+'/normalized-pcm.json';value=get(name)
    assert value['status']=='complete' and value['decode_returncode']==0
    assert value['canonical']['frames']==88200 and value['canonical']['sample_rate_hz']==44100 and value['canonical']['channels']==2
    assert value['configuration']['cpu_threads']==2 and value['configuration']['full_source'] is True
    assert value['configuration']['duration_truncation'] is False and value['configuration']['padding_or_trim'] is False
    assert value['coordinate_scope']['musical_phase_qualified'] is False and value['coordinate_scope']['native_frame_mapping']=='not_measured'
    assert '-t' not in value['command']
    decoder.append({'member':name,'source':value['source'],'output_frames':88200,'sample_rate_hz':44100,'channels':2,'musical_phase_qualified':False})
for i in range(2):
    status=get('producer/producer/residual-worker-'+str(i)+'/job-status.json')
    assert status['status']=='complete' and status['cleanup_complete'] is True

with zipfile.ZipFile(R/p['source_archive']['path']) as z:
    assert len(z.namelist())==160 and z.testzip() is None and z.read('COMMAND-MANIFEST.json')==bodies['COMMAND-MANIFEST.json']
    freeze=j(z.read('SOURCE-FREEZE.json'))
    assert len(freeze['owned_files'])==158 and len(freeze['canonical_external_files'])==295
    for row in freeze['owned_files']:
        check(row);name=row['path'].split('/packet/',1)[1]
        assert z.read(name)==(R/row['path']).read_bytes()
    for row in freeze['canonical_external_files']:check(row)
    flat={('/workspaces/djai-engine/'+r['path']):r['sha256'] for r in freeze['canonical_external_files'] if Path(r['path']).parent==Path('src/djai')}
    assert guard['source_hashes_at_launch']==flat

report={'schema':'prepared-mix-connected110-actual-independent-v1','status':'qualified_original_failed_run',
    'original_archive':{'bytes':len(packed),'sha256':sha(packed),'members':len(names),'original_records':len(records)},
    'raw_capture':{'bytes':len(raw),'sha256':sha(raw),'unique_complete_frame':True,'ssh_returncode':1},
    'outcomes':{'PASS':106,'FAIL':4,'ERROR':0,'SKIP':0},'exact_110_case_ids_in_original_order':True,
    'outcomes_by_test_module':{k:dict(v) for k,v in groups.items()},'failed_cases':failed,
    'guard':{k:guard.get(k) for k in ('status','returncode','error','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','source_inventory_unchanged','limits')},
    'source_join':{'operator':p['operator'],'source_archive':p['source_archive'],'freeze':p['source_freeze'],
        'candidate_rows':158,'candidate_python':142,'canonical_rows':295,'all_453_local_held_bodies_rechecked':True,
        'flat_canonical_guard_launch_hashes_exact':True,'original_operator_terminal_postflight_errors':[]},
    'core_jobs':jobs,'direct_decoder_results':decoder,
    'qualified_scope':['Original twelve proof-persistence controls passed, including strict same-byte owner substitution and original-field mutation refusals.',
        'Eleven generated full-source decoder controls and eight wrapper controls passed for this exact candidate; six original direct decoder JSONs retain88200frames/stereo44100, with phase explicitly unqualified.',
        'Six pure ordering controls passed. One shuffled-render control and all three original5/6/7-bar render controls failed immediately after create_mix returned planning failure; subsequent waveform/assertion sections did not execute.',
        'Sixty-nine controlled queue/learned binding/genuine producer cases passed; real models/calibration are replaced by explicit fixtures. q9 actual core retains expected unsupported outcome, not playable output.',
        'No connected PCM observation was published. Error changed from original dependency failure to semantic authority failure; exact inner semantic-buffer mismatch was not recorded.'],
    'unverified':['Guard overall failed. Its flat source-success flag is absent on failure; inspected operator original full source pre/post enforcement and terminal join remain separate evidence.',
        'Observed resource samples were within grant; sampled process monitoring is not universal kernel containment.',
        'No actual four rendered mixes, real-song transition quality, learned bar/stem/word calibration, decoded frontend alignment, full regression, Windows customer flow or exact-head CI acceptance.',
        'No cloud accesses, target imports, numerical rerun, canonical edits, publication, merge or cleanup performed by reviewer.'],
    'merge_clearance':False,'engine_ready':False}
for row in freeze['owned_files']+freeze['canonical_external_files']:check(row)
assert (C/'SSH.stdout.txt').read_bytes()==raw and (C/'ORIGINAL-METADATA.zip').read_bytes()==packed
out=H/'QUALIFIED-FAILED.json'
with out.open('xb') as f:f.write((json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'receipt':ref(out),'outcomes':report['outcomes'],'guard':report['guard']},sort_keys=True))
