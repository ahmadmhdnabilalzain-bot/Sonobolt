"""Finite stdlib-only qualification of the original connected TEST-only GREEN."""
import base64
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

ROOT=Path(__file__).resolve().parents[2]
ACTUAL=ROOT/'.runtime/connected-prepared-green-stream-actual-bec4d7d8c9f24839bf6cb51b622b0991'
SOURCE=ROOT/'.runtime/prepared-public-controller-integration-preparation/green'
OUTPUT=Path(__file__).with_name('QUALIFIED.json')
HELD={}

def sha(raw):return hashlib.sha256(raw).hexdigest()

def stamp(path):
    s=path.lstat();return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def read(path):
    before=stamp(path);raw=path.read_bytes();assert stamp(path)==before
    if path in HELD:assert HELD[path]==(before,raw)
    else:HELD[path]=(before,raw)
    return raw

def ref(path):
    raw=read(path);return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':sha(raw)}

def main():
    archive=ACTUAL/'ORIGINAL-METADATA.zip';raw=read(archive)
    assert (len(raw),sha(raw))==(122655,'4bbacc77dfcabe14765963d72b635610a6879bef9cfaed11e7018ce6b019bc7a')
    stream=read(ACTUAL/'SSH.stdout.txt').splitlines()
    first=[i for i,s in enumerate(stream) if s.startswith(b'CONNECTED_PREPARED_GREEN_METADATA_BEGIN ')]
    last=[i for i,s in enumerate(stream) if s.startswith(b'CONNECTED_PREPARED_GREEN_METADATA_END ')]
    assert len(first)==len(last)==1 and first[0]<last[0]
    assert stream[first[0]].split()[1:]==stream[last[0]].split()[1:]==[str(len(raw)).encode(),sha(raw).encode()]
    assert base64.b64decode(b''.join(stream[first[0]+1:last[0]]),validate=True)==raw
    assert read(ACTUAL/'SSH.EXIT.txt').strip()==b'0'
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==20
        payload={n:z.read(n) for n in z.namelist()}
    for name,body in payload.items():assert read(ACTUAL/'metadata'/name)==body
    collection=json.loads(payload['COLLECTION.json'])
    records=collection['original_records'];assert len(records)==19
    by_member={r['archive_member']:r for r in records};assert len(by_member)==19
    assert set(by_member)==set(payload)-{'COLLECTION.json'}
    for name,row in by_member.items():
        r=row['original_reference'];assert(len(payload[name]),sha(payload[name]))==(r['bytes'],r['sha256'])
        assert row['original_physical'][4]==r['bytes']
    get=lambda name:json.loads(payload[name])
    guard=get('guard/result.json');dispatch=get('operator/DISPATCH.json');terminal=get('operator/TERMINAL.json')
    plan_raw=read(SOURCE/'COMMAND-MANIFEST.json');freeze_raw=read(SOURCE/'SOURCE-FREEZE.json')
    plan=json.loads(plan_raw);freeze=json.loads(freeze_raw)
    for k,body in (('source_freeze_reference',freeze_raw),('source_manifest_reference',plan_raw)):
        assert collection[k]==dispatch[k]
        assert (collection[k]['bytes'],collection[k]['sha256'])==(len(body),sha(body))
    assert dispatch['command']==plan['guard_argv'] and guard['command']==plan['child_argv']
    assert guard['limits']==plan['limits']==dispatch['limits']=={
        'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert guard['status']=='complete' and guard['returncode']==terminal['returncode']==collection['operator_returncode']==0
    assert 0<guard['elapsed_seconds']<600 and 0<guard['peak_process_tree_rss_mib']<3072
    assert guard['minimum_sampled_available_memory_mib']>=256
    omitted=[k for k in ('source_inventory_unchanged','stdout_sha256','stderr_sha256') if k not in guard]
    assert omitted==[] and guard['source_inventory_unchanged'] is True
    for leaf in ('stdout','stderr'):assert sha(payload['guard/'+leaf+'.txt'])==guard[leaf+'_sha256']
    expected_post={'candidate_production_members':129,'candidate_rows':135,'canonical_external_rows':314,
        'canonical_permanent_members':126,'canonical_production_members':116,'canonical_script_members':53,'errors':[]}
    assert collection['source_postflight']==terminal['source_postflight']==expected_post
    assert collection['original_omissions']==[] and collection['qualification_claimed'] is False
    assert len(freeze['candidate_files'])==135 and len(freeze['canonical_external_files'])==314
    for root,rows in ((SOURCE,freeze['candidate_files']),(ROOT,freeze['canonical_external_files'])):
        for row in rows:
            b=read(root/row['path']);assert(len(b),sha(b))==(row['bytes'],row['sha256'])
    for root,folder,key in ((SOURCE,'src/djai','candidate_production_members'),(ROOT,'src/djai','canonical_production_members'),
                            (ROOT,'tests','canonical_permanent_test_members'),(ROOT,'scripts','canonical_script_members')):
        assert sorted(p.relative_to(root).as_posix() for p in (root/folder).rglob('*.py'))==freeze[key]
    canon={r['path']:r for r in freeze['canonical_external_files']}
    expected_launch={'/workspaces/djai-engine/'+p:canon[p]['sha256'] for p in freeze['canonical_production_members']}
    assert guard['source_hashes_at_launch']==expected_launch and len(expected_launch)==116
    xml=payload['tests.xml'];assert b'<!DOCTYPE' not in xml.upper() and b'<!ENTITY' not in xml.upper()
    cases=ET.fromstring(xml).findall('.//testcase')
    assert [(c.get('classname'),c.get('name')) for c in cases]==[(r['classname'],r['name']) for r in plan['expected_cases']]
    assert len(cases)==5 and not any(any(c.tag in ('failure','error','skipped') for c in case) for case in cases)
    observed=get('control/CONNECTED-OBSERVATION.json');state=observed['controller_state']
    assert state==get('controller/controller-result.json')
    assert state['status']==observed['public_result']['status']=='complete_TEST_set' and state['returncode']==0
    assert not state.get('error')
    assert state['cleanup_complete'] is True and state['cleanup_state']=='verified'
    assert not state.get('cleanup_error') and not state.get('persistence_error')
    core=get('core/result.json');assert core==get('controller/cli-result.json')==observed['public_result']
    assert core['status']=='complete_TEST_set' and core['qualification']=='independently_composed_TEST_only'
    assert core['production_activation'] is False and core['completed_analyses']==len(core['map_paths'])==len(core['automatic_analysis'])==3
    prepared=get('core/prepared-result.json');clock=get('core/prepared-clock.json');render=get('core/prepared-render.json')
    assert prepared['status']==render['status']=='complete_TEST_set' and prepared['accepted_instrumental_entry_policy'] is False
    for key,name in (('manifest_reference','core/prepared-result.json'),('planning_reference','core/prepared-clock.json')):
        r=core['prepared_entry_policy'][key];assert (r['bytes'],r['sha256'])==(len(payload[name]),sha(payload[name]))
    assert (core['render']['manifest_reference']['bytes'],core['render']['manifest_reference']['sha256'])==(len(payload['core/prepared-render.json']),sha(payload['core/prepared-render.json']))
    assert (render['frames'],render['sample_rate_hz'],render['channels'])==(3307500,44100,2)
    assert len(prepared['prepared_entry_references'])==3 and all(r['prepared_bar_count']==8 and r['audible_occurrence_added'] is False for r in prepared['prepared_entry_references'])
    assert len(clock['prepared_events'])==5 and len(clock['transitions'])==2
    launch=get('controller/worker-launch.json');execution=launch['execution']
    assert execution['deadline_monotonic']==execution['started_monotonic']+600
    assert execution['memory_mib']==3072 and execution['available_floor_mib']==256
    assert execution['supervisor_pid']==observed['parent_pid']!=observed['original_worker_pid']
    assert observed['original_worker_birth']>0
    source_rows={r['path']:r for r in freeze['candidate_files']}
    inv=execution['implementation']['source_inventory'];assert len(inv)==129
    assert {r['name'] for r in inv}=={p.removeprefix('src/djai/') for p in freeze['candidate_production_members']}
    assert len({r['archive_path'] for r in inv})==129
    for row in inv:
        original=source_rows['src/djai/'+row['name']]
        assert row['sha256']==original['sha256']==row['source_original']['sha256']==row['archive_original']['sha256']
        assert row['source_original']['bytes']==row['archive_original']['bytes']==original['bytes']
    control_ref=by_member['control/CONTROL.json']['original_reference']
    assert observed['original_control_reference']==control_ref
    bound=launch['private_prepared_control']['originals'][0]
    assert {k:bound[k] for k in ('path','bytes','sha256')}==control_ref
    assert bound['physical']==by_member['control/CONTROL.json']['original_physical']
    request=get('core/request.json');source_refs=get('control/CONTROL.json')['rows']
    request_copy=dict(request);digest=request_copy.pop('request_sha256')
    assert sha(json.dumps(request_copy,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())==digest
    assert request['target_frames']==3307500 and request['requested_duration_seconds']==75
    assert request['all_uploaded_tracks_required'] is True and request['instructions']['text']==''
    assert [r['source_path'] for r in request['tracks']]==launch['paths']
    assert [r['source_sha256'] for r in request['tracks']]==[r['source']['sha256'] for r in source_refs]
    assert prepared['automatic_closures']==[r['closure'] for r in core['automatic_analysis']]
    assert [r['path'] for r in prepared['map_references']]==core['map_paths']
    assert render['status']=='complete_TEST_set' and render['production_activation'] is False
    for k in ('path','bytes','sha256','frames','sample_rate_hz','channels','global_constant_attenuation'):
        assert render[k]==core['render'][k]
    assert all(e['incoming_intro_bars']==8 and e['incoming_intro_beat_count']==32 and len(e['shared_beat_frames'])==33 for e in clock['transitions'])
    assert state['output_path']==render['path'] and state['output_sha256']==render['sha256']
    assert (state['frames'],state['sample_rate_hz'])==(3307500,44100)
    oldq=ref(ROOT/'.runtime/connected-prepared-red-actual-independent/RED-QUALIFIED.json')
    assert (oldq['bytes'],oldq['sha256'])==(30890,'9e841bb4cddac89cbed3bda4e333c2df60d9b09daf696189533408884c20dff5')
    conclusion={'schema':'connected-prepared-controller-five-controls-qualified-v1',
      'status':'qualified_actual_private_TEST_controller_five_controls',
      'outcome':{'passed':5,'failed':0,'errors':0,'skipped':0,'cases':plan['expected_cases'],
        'guard_exit':0,'worker_exit':0,'controller_status':'complete_TEST_set','public_status':'complete_TEST_set'},
      'archive_reference':ref(archive),'stream_reference':ref(ACTUAL/'SSH.stdout.txt'),
      'checker_reference':ref(Path(__file__)),'original_cloud_records':records,
      'command_manifest_reference':ref(SOURCE/'COMMAND-MANIFEST.json'),'source_freeze_reference':ref(SOURCE/'SOURCE-FREEZE.json'),
      'guard':{'original_reference':by_member['guard/result.json']['original_reference'],'limits':guard['limits'],
        'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],
        'minimum_sampled_available_memory_mib':guard['minimum_sampled_available_memory_mib'],
        'producer_source_inventory_unchanged':guard['source_inventory_unchanged'],
        'producer_stream_hashes':{k:guard[k+'_sha256'] for k in ('stdout','stderr')},'absent_producer_fields':omitted},
      'source_audit':{'all_local449_rows_hash_exact':True,'canonical_launch_inventory116_exact':True,
        'private_worker_source_inventory129_matches_candidate':True,'producer_terminal_postflight':expected_post,
        'original_physical_continuity':'Original collector and producer report original cloud ownership; reviewer checked complete retained metadata and local source bodies, not the cloud filesystem.'},
      'connected_evidence':{'original_request_digest':digest,'sources':3,'duration_seconds':75,'original_clock_events':5,'transitions':2,
        'prepared_entries':3,'metadata_entry_bars':[8,8,8],'incoming_shared_intervals':[32,32],
        'render_reference':{k:render[k] for k in ('path','bytes','sha256')},'render_geometry':{'frames':3307500,'sample_rate_hz':44100,'channels':2,'subtype':'FLOAT'},
        'header_and_source_hash_assertions':'Reached and passed in unchanged original connected test; no local PCM decoded/read.',
        'controller_cleanup_complete':True,'cleanup_state':'verified','original_parent_pid':observed['parent_pid'],
        'original_worker_pid':observed['original_worker_pid'],'original_worker_birth':observed['original_worker_birth'],
        'exact_public_saved_core_and_stdout_equal':True,'all_positive_test_assertions_reached':True,
        'four_scope_refusals':[r['name'] for r in plan['expected_cases'][1:]]},
      'earlier_expected_RED_preserved':oldq,
      'limits':['Actual five software/controlled-music cases only, one genuine three-track input-order eight-bar75-second private render.',
        'No additional render for four malformed-scope negatives; they test missing authority/natural label/production promotion/unqualified launch, not all possible manifest corruption.',
        'Original controller exposes complete_TEST_set literally and preserves independently_composed_TEST_only qualification with production_activation false.',
        'Actual positive assertions establish this finite controller-worker transport and rendered header/source joins. No independent listening or natural acoustic-quality assessment.',
        'No natural meter/voice absence, Arabic singing coverage, artistic acceptance, general customer eligibility, four-bar endpoint, canonical activation or CI acceptance.',
        'All qualification work used stdlib metadata only; no cloud calls, target imports, tests, models or media bodies.'],
      'natural_acceptance':False,'canonical_activation':False}
    for p,(s,b) in HELD.items():assert stamp(p)==s and p.read_bytes()==b and stamp(p)==s
    body=json.dumps(conclusion,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()+b'\n'
    with OUTPUT.open('xb') as f:f.write(body)
    assert OUTPUT.read_bytes()==body
    print(json.dumps({'path':OUTPUT.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':sha(body)}))

if __name__=='__main__':main()
