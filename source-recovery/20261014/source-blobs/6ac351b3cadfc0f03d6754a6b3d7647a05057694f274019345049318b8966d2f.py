"""Finite stdlib-only qualification of the original connected status-boundary RED."""
import base64
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

ROOT=Path(__file__).resolve().parents[2]
ACTUAL=ROOT/'.runtime/connected-prepared-red-stream-actual-6b3efb4584e545718a54f1e459381607-recovered-cwd'
SOURCE=ROOT/'.runtime/prepared-public-controller-integration-preparation/red'
EARLY=ROOT/'.runtime/connected-prepared-red-stream-actual-6b3efb4584e545718a54f1e459381607'
OUTPUT=Path(__file__).with_name('RED-QUALIFIED.json')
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
    assert (len(raw),sha(raw))==(118437,'3d5b753fd9a539d1bf02e88259714db96e3c53551b673c14832c1ad5758be519')
    stream=read(ACTUAL/'SSH.stdout.txt').splitlines()
    first=[i for i,s in enumerate(stream) if s.startswith(b'CONNECTED_PREPARED_RED_METADATA_BEGIN ')]
    last=[i for i,s in enumerate(stream) if s.startswith(b'CONNECTED_PREPARED_RED_METADATA_END ')]
    assert len(first)==len(last)==1 and first[0]<last[0]
    assert stream[first[0]].split()[1:]==stream[last[0]].split()[1:]==[str(len(raw)).encode(),sha(raw).encode()]
    assert base64.b64decode(b''.join(stream[first[0]+1:last[0]]),validate=True)==raw
    assert read(ACTUAL/'SSH.EXIT.txt').strip()==b'1'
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
    assert guard['status']=='failed' and guard['returncode']==terminal['returncode']==collection['operator_returncode']==1
    assert 0<guard['elapsed_seconds']<600 and 0<guard['peak_process_tree_rss_mib']<3072
    assert guard['minimum_sampled_available_memory_mib']>=256
    omitted=[k for k in ('source_inventory_unchanged','stdout_sha256','stderr_sha256') if k not in guard]
    assert len(omitted)==3
    expected_post={'candidate_production_members':129,'candidate_rows':134,'canonical_external_rows':314,
        'canonical_permanent_members':126,'canonical_production_members':116,'canonical_script_members':53,'errors':[]}
    assert collection['source_postflight']==terminal['source_postflight']==expected_post
    assert collection['original_omissions']==[] and collection['qualification_claimed'] is False
    assert len(freeze['candidate_files'])==134 and len(freeze['canonical_external_files'])==314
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
    assert len(cases)==1 and len(cases[0].findall('failure'))==1 and not cases[0].findall('error') and not cases[0].findall('skipped')
    failure=cases[0].find('failure');assert "assert state['status']=='complete_TEST_set'" in failure.text
    assert 'test_connected_prepared_controller.py:84: AssertionError' in failure.text
    observed=get('control/CONNECTED-OBSERVATION.json');state=observed['controller_state']
    assert state==get('controller/controller-result.json')
    assert state['status']==observed['public_result']['status']=='failed' and state['returncode']==2
    assert state['error']=={'type':'ValueError','message':'CLI returned an invalid final job result; see the retained logs.'}
    assert state['cleanup_complete'] is True and state['cleanup_state']=='verified'
    assert not state.get('cleanup_error') and not state.get('persistence_error')
    core=get('core/result.json');assert core==get('controller/cli-result.json')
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
    early={p.name:ref(p) for p in sorted(EARLY.iterdir()) if p.is_file()}
    assert read(EARLY/'SSH.stdout.txt')==b'' and b'exit status 127' in read(EARLY/'SSH.stderr.txt')
    conclusion={'schema':'connected-prepared-controller-expected-red-qualified-v1',
        'status':'qualified_actual_expected_status_boundary_failure',
        'outcome':{'passed':0,'failed':1,'errors':0,'skipped':0,'case':plan['expected_cases'][0],
            'failure_line':84,'guard_exit':1,'worker_exit':2,'public_status':'failed','core_status':'complete_TEST_set'},
        'archive_reference':ref(archive),'stream_reference':ref(ACTUAL/'SSH.stdout.txt'),
        'checker_reference':ref(Path(__file__)),'original_cloud_records':records,
        'command_manifest_reference':ref(SOURCE/'COMMAND-MANIFEST.json'),'source_freeze_reference':ref(SOURCE/'SOURCE-FREEZE.json'),
        'guard':{'original_reference':by_member['guard/result.json']['original_reference'],'limits':guard['limits'],
            'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],
            'minimum_sampled_available_memory_mib':guard['minimum_sampled_available_memory_mib'],
            'absent_failed_producer_fields':omitted},
        'locally_computed_stream_digests':{k:sha(payload['guard/'+k+'.txt']) for k in ('stdout','stderr')},
        'source_audit':{'all_local448_rows_hash_exact':True,'canonical_launch_inventory116_exact':True,
            'private_worker_source_inventory129_matches_candidate':True,'producer_terminal_postflight':expected_post,
            'original_physical_continuity':'Attributed to original source/metadata stream producer; no cloud filesystem reproof by reviewer.'},
        'diagnosis':'Genuine prepared core and saved renderer complete_TEST_set cross the unchanged worker status boundary as exit2; the original controller rejects the final result and returns failed. The first status assertion fails as prospectively specified.',
        'reached':{'prepared_core_completed_analyses':3,'prepared_entries':3,'metadata_entry_bars':[8,8,8],
            'prepared_clock_events':5,'prepared_clock_transitions':2,'recorded_render_frames':3307500,
            'recorded_render_rate':44100,'recorded_render_channels':2,'controller_cleanup_complete':True,
            'controller_cleanup_state':'verified','original_parent_pid':observed['parent_pid'],
            'original_worker_pid':observed['original_worker_pid'],'original_worker_birth':observed['original_worker_birth']},
        'unreached':'Every test assertion after line84, including public success/zero worker exit, later source/launch checks and final PCM header/hash oracles, was short-circuited. Metadata joins independently checked here do not turn those assertions into passes.',
        'prior_attempt':{'records':early,'classification':'SSH relative interpreter not found before operator; no guard/model/render claimed; distinct from recovered absolute-interpreter run.'},
        'qualifier_setup_correction':'Initial metadata-only checker assumed a seven-field CONTROL physical record; the actual producer schema includes its parent chain as field8. Exact whole-record equality is now required. Initial checker stopped before writing qualification; no original evidence changed.',
        'limits':['Failed guard stdout/stderr/post-source fields remain absent; separate producer collection postflight and local digests are explicitly attributed.',
                  'No local PCM/model reads, project imports, numerical execution or cloud calls. Recorded render identity/geometry comes from original metadata, not independent listening or media hashing.',
                  'This is intended RED qualification, not GREEN/public completion, natural instrumental eligibility, expert/artistic acceptance or canonical activation.'],
        'natural_acceptance':False,'canonical_activation':False}
    for p,(s,b) in HELD.items():assert stamp(p)==s and p.read_bytes()==b and stamp(p)==s
    body=json.dumps(conclusion,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()+b'\n'
    with OUTPUT.open('xb') as f:f.write(body)
    assert OUTPUT.read_bytes()==body
    print(json.dumps({'path':OUTPUT.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':sha(body)}))

if __name__=='__main__':main()
