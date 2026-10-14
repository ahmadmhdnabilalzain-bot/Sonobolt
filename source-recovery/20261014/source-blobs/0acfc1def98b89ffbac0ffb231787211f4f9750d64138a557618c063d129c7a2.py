"""Independently qualify retained eleven-case failed run; JSON/XML only."""
import base64
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path
import stat
import xml.etree.ElementTree as ET
import zipfile
R=Path('C:/Users/Opera/Projects/DJAI');H=R/'.runtime/prepared-mix-connected-union-independent'
O=R/'.runtime/prepared-mix-render-recovery-preparation/corrected-source-successor'
C=R/'.runtime/prepared-mix-render11-stream-actual-71a6651bf5e341088e1a68462e28a8d3'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':sha(b)}
def check(row):assert ref(R/row['path'])==row,row
def j(b):return json.loads(b)
def get(name):return j(bodies[name])
raw=(C/'SSH.stdout.txt').read_bytes();packed=(C/'ORIGINAL-METADATA.zip').read_bytes()
assert (len(raw),sha(raw))==(320347,'68d5a481a3191a51141eea5951f7606689feffa4e14e39465d27129ec0b42637')
assert (len(packed),sha(packed))==(240086,'5d21b7551f2073cac9c64f5e233bd3ee992891797580170e1fb3284dae2bbe14')
lines=raw.decode('utf-8-sig').splitlines()
assert lines[0]=='PREPARED_MIX_RENDER_ELEVEN_METADATA_BEGIN '+str(len(packed))+' '+sha(packed)
assert lines[-1]=='PREPARED_MIX_RENDER_ELEVEN_METADATA_END '+str(len(packed))+' '+sha(packed)
assert sum(x.startswith('PREPARED_MIX_RENDER_ELEVEN_METADATA_BEGIN ') for x in lines)==1
assert sum(x.startswith('PREPARED_MIX_RENDER_ELEVEN_METADATA_END ') for x in lines)==1
assert base64.b64decode(''.join(lines[1:-1]),validate=True)==packed and (C/'SSH.EXIT.txt').read_text().strip()=='1'
with zipfile.ZipFile(io.BytesIO(packed)) as z:
    names=z.namelist();infos=z.infolist()
    assert len(names)==len(set(names))==33 and z.testzip() is None
    assert all(i.file_size<=4*1024**2 and not i.is_dir() and not i.flag_bits&1 and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) for i in infos)
    assert sum(i.file_size for i in infos)<=32*1024**2
    bodies={name:z.read(name) for name in names}
    for name,body in bodies.items():assert (C/'metadata'/name).read_bytes()==body
collection=get('COLLECTION.json');records=collection['original_records']
assert collection['schema']=='prepared-mix-render-eleven-original-metadata-stream-v1'
assert len(records)==32 and {row['archive_member'] for row in records}==set(names)-{'COLLECTION.json'}
assert len({row['original_reference']['path'] for row in records})==32
for row in records:
    b=bodies[row['archive_member']];r=row['original_reference'];physical=row['original_physical']
    assert (len(b),sha(b))==(r['bytes'],r['sha256']) and physical[4]==r['bytes'] and physical[3]==1 and stat.S_ISREG(physical[2])
p=j((O/'SOURCE-PROPOSAL.json').read_bytes())
for key in ('operator','source_archive','source_freeze','command_manifest'):check(p[key])
plan=get('COMMAND-MANIFEST.json');dispatch=get('operator/DISPATCH.json');terminal=get('operator/TERMINAL.json');runtime=get('operator/RUNTIME.json');guard=get('guard/result.json')
assert bodies['COMMAND-MANIFEST.json']==(R/p['command_manifest']['path']).read_bytes()
assert dispatch['command']==plan['guard_argv'] and guard['command']==plan['child_argv']
assert guard['limits']==dispatch['limits']==plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert guard['status']=='failed' and guard['returncode']==terminal['returncode']==collection['operator_returncode']==1
assert collection['guard_status_as_recorded']=='failed' and collection['guard_returncode_as_recorded']==1
assert terminal['status']=='closed_guard_returned'
post={'canonical_external_rows':295,'candidate_rows':159,'canonical_source_count':116,'canonical_test_count':126,'canonical_script_count':53,'candidate_source_count':142,'errors':[]}
assert collection['source_postflight']==terminal['source_postflight']==post
assert runtime['boot_id']==dispatch['boot_id']==plan['boot_id_required']=='1c890479-4686-4cb8-974c-130a193a7898'
assert runtime['model_calls']==plan['maximum_optional_model_calls']==0
assert collection['counts_not_inferred'] is True and collection['qualification_claimed'] is False and collection['media_or_model_bodies_collected'] is False
for k,lo,hi in [('elapsed_seconds',0,600),('peak_process_tree_rss_mib',0,3072),('minimum_sampled_available_memory_mib',256,float('inf'))]:
    v=guard[k];assert type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi
cases=list(ET.fromstring(bodies['tests.xml']).iter('testcase'))
ids=[{'classname':c.attrib['classname'],'name':c.attrib['name']} for c in cases]
assert ids==plan['expected_cases']==p['expected_cases'] and len(ids)==len({tuple(i.values()) for i in ids})==11
counts=Counter();outcomes=[]
for case,identity in zip(cases,ids):
    tags=[t for t in ('failure','error','skipped') if case.find(t) is not None];assert len(tags)<=1
    outcome={'failure':'FAIL','error':'ERROR','skipped':'SKIP'}.get(tags[0] if tags else '', 'PASS')
    counts[outcome]+=1
    outcomes.append({**identity,'outcome':outcome,'failure_text':case.find(tags[0]).text if tags else None})
assert dict(counts)=={'FAIL':4,'PASS':7}
assert [r['outcome'] for r in outcomes]==['FAIL']*4+['PASS']*7
assert all("'function' object has no attribute '_verify_assets'" in r['failure_text'] for r in outcomes[:4])
assert '4 failed, 7 passed' in bodies['guard/stdout.txt'].decode('utf-8')
jobs=[]
for i in range(4):
    prefix='jobs/'+str(i)+'/'
    core=get(prefix+'result.json');request=get(prefix+'request.json')
    assert core['manifest_path']==core['output_directory']+'/result.json' and core['request_path']==core['output_directory']+'/request.json'
    assert core['status']=='failed' and core['completed_analyses']==len(core['automatic_analysis'])==len(core['map_paths'])==3
    assert core['failed_at_stage']=='planning' and core['error']=={'type':'AttributeError','message':"'function' object has no attribute '_verify_assets'"}
    assert core['execution']['planning'] is None and core.get('render') is None
    assert not any(name.startswith(prefix+'prepared/') for name in bodies)
    for k,canonical in enumerate(core['execution']['canonical_maps']):
        report=get(prefix+'map-'+str(k)+'.json')
        assert sha(bodies[prefix+'map-'+str(k)+'.json'])==canonical['sha256']
        assert report['source']['sha256']==request['tracks'][k]['source_sha256']==core['automatic_analysis'][k]['closure']['source_sha256']
    jobs.append({'member':prefix+'result.json','status':'failed','completed_analyses':3,'failed_at_stage':'planning',
        'error':core['error'],'original_output_directory':core['output_directory'],'planning_published':False,'render_published':False})
order=get('jobs/1/ORDER-CONNECTED-RESULT.json')
assert order['status']=='failed' and order['error']==jobs[1]['error'] and order['render'] is None
assert not any(n.endswith('ORDER-CONNECTED-PCM-OBSERVATION.json') for n in bodies)
with zipfile.ZipFile(R/p['source_archive']['path']) as z:
    assert len(z.namelist())==161 and z.testzip() is None and z.read('COMMAND-MANIFEST.json')==bodies['COMMAND-MANIFEST.json']
    freeze=j(z.read('SOURCE-FREEZE.json'))
    assert len(freeze['owned_files'])==159 and len(freeze['canonical_external_files'])==295
    for row in freeze['owned_files']:
        check(row);name=row['path'].split('/packet/',1)[1];assert z.read(name)==(R/row['path']).read_bytes()
    for row in freeze['canonical_external_files']:check(row)
    flat={'/workspaces/djai-engine/'+row['path']:row['sha256'] for row in freeze['canonical_external_files'] if Path(row['path']).parent==Path('src/djai')}
    assert guard['source_hashes_at_launch']==flat
report={'schema':'prepared-mix-render-eleven-actual-independent-v1','status':'qualified_original_failed_run',
    'original_archive':{'bytes':len(packed),'sha256':sha(packed),'members':33,'original_records':32},
    'raw_capture':{'bytes':len(raw),'sha256':sha(raw),'unique_complete_frame':True,'ssh_returncode':1},
    'outcomes':{'PASS':7,'FAIL':4,'ERROR':0,'SKIP':0},'exact_cases_in_original_order':outcomes,
    'guard':{k:guard.get(k) for k in ('status','returncode','error','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','source_inventory_unchanged','limits')},
    'source_join':{'operator':p['operator'],'source_archive':p['source_archive'],'freeze':p['source_freeze'],'all_454_local_held_bodies_rechecked':True,
        'candidate_rows':159,'candidate_python':142,'canonical_rows':295,'flat_guard_launch_hashes_exact':True,'operator_terminal_postflight_errors':[]},
    'failed_core_jobs':jobs,
    'qualified_scope':['Seven reached genuine from_reports bookkeeping controls passed: separate compiled/transport handoff and original compiled/transport/map-owner/report/context/source-owner mutation refusal. Fake validator/producer/compiler/terminal are explicit; no rendering in these controls.',
        'All four unchanged previously failed rendered cases now fail at AttributeError before final output/PCM assertions. Their original sources/reports/analysis closure identities remain joined. No planning or prepared-result receipt, playable master, or order PCM observation published in retained metadata.',
        'New error replaces earlier semantic-authority failure. Retained natural_execution source imports package render_set asR while package exports a same-named function; actual error identifies missing_verify_assets on function. Precise inner exception stack and temporary asset inventory were not retained.'],
    'unverified':['No final four rendered mixes, bass/voice/phase assertions, musical quality or customer readiness earned by this run.',
        'Overall guard failed; flat source-success flag is absent on failure. Separate original operator full pre/post source enforcement and terminal join were checked.',
        'Observed resource samples stayed within grant; process monitoring is not universal kernel containment.',
        'Whole regression, normalized producer/frontend integration, natural calibration, native Windows customer flow and exact-head CI remain pending.',
        'No target imports, cloud accesses, numerical rerun, canonical edits, publication or merge performed by reviewer.'],
    'merge_clearance':False,'engine_ready':False}
for row in freeze['owned_files']+freeze['canonical_external_files']:check(row)
assert (C/'SSH.stdout.txt').read_bytes()==raw and (C/'ORIGINAL-METADATA.zip').read_bytes()==packed
out=H/'RENDER-ELEVEN-QUALIFIED-FAILED.json'
with out.open('xb') as h:h.write((json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'receipt':ref(out),'outcomes':report['outcomes'],'guard':report['guard']},sort_keys=True))
