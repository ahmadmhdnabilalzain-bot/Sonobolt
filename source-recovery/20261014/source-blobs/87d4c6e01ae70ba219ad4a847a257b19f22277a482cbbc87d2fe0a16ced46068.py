"""Source-only construction of the finite prospective128 regression packet."""
from pathlib import Path
import ast
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).parent
ATTEMPT='6d742fe2d9f04bb89aeb8c1eb2b7b40d'
MIRROR='/tmp/djai-canonical128-full-regression-'+ATTEMPT
REMOTE_OPERATOR='/tmp/dispatch_canonical128_full_regression_'+ATTEMPT+'.py'
REMOTE_ARCHIVE='/tmp/canonical128-full-regression-source-'+ATTEMPT+'.zip'
PREDECESSOR=ROOT/'.runtime/jamalt-discovery-prerequisite-recovery/fresh-fullmirror'
PROJECTION=ROOT/'.runtime/customer-readiness-next-step/canonical128-projection'

def digest(b):return hashlib.sha256(b).hexdigest()
def encoded(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def reference(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':digest(b)}
def save(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)

old=json.loads((PREDECESSOR/'INTAKE-MANIFEST.json').read_bytes())
projection=json.loads((PROJECTION/'SOURCE-PROPOSAL.json').read_bytes())
packet=OUT/'packet';packet.mkdir(exist_ok=False)
payload={}
for row in projection['targets']:
    b=(ROOT/row['proposed']['path']).read_bytes()
    assert (len(b),digest(b))==(row['proposed']['bytes'],row['proposed']['sha256'])
    payload[row['target']]=b
payload['regression/test_canonical_prepared_refusal.py']=(OUT/'test_canonical_prepared_refusal.py').read_bytes()
for name,body in payload.items():ast.parse(body);save(packet/name,body)
assert len(payload)==17
rows=[]
for row in old['rows']:
    if row['path'] in payload:continue
    rows.append(dict(row,source_kind='original_root'))
for name,body in payload.items():rows.append({'path':name,'bytes':len(body),'sha256':digest(body),'source_kind':'sealed_packet'})
rows.sort(key=lambda r:r['path'])
assert len(rows)==337 and len({r['path'] for r in rows})==337
for row in old['rows']:
    if row['path']=='models/basic-pitch/nmp.onnx':continue
    body=(ROOT/row['path']).read_bytes();assert (len(body),digest(body))==(row['bytes'],row['sha256']),row['path']
membership=dict(old['membership'])
membership['src/djai']=sorted(row['path'] for row in rows if row['path'].startswith('src/djai/') and row['path'].endswith('.py'))
assert len(membership['src/djai'])==128 and len(membership['tests'])==126 and len(membership['scripts'])==53
python='/workspaces/djai-engine/.venv/bin/python'
child=[python,'-B','-m','pytest','-q','-vv','-p','no:cacheprovider','--basetemp='+MIRROR+'/.runtime/pytest-work','--junitxml='+MIRROR+'/.runtime/tests.xml','tests','regression/test_canonical_prepared_refusal.py']
command=[python,'-B',MIRROR+'/scripts/run_guarded_check.py','--minimum-launch-mib','1536','--',*child]
manifest={'schema':'prospective-canonical128-full-regression-intake-v1','status':'source_only_not_executed',
 'original_root':'/workspaces/djai-engine','mirror_root':MIRROR,'original_rows':old['rows'],'mirror_rows':rows,
 'original_membership':old['membership'],'mirror_membership':membership,'packet_rows':[{'path':n,'bytes':len(b),'sha256':digest(b)} for n,b in sorted(payload.items())],
 'limits':old['limits'],'environment':dict(old['environment'],PYTHONPATH=MIRROR+'/src',TMPDIR=MIRROR+'/.runtime/temp'),
 'tool_probe_inherited_PATH':old['tool_probe_inherited_PATH'],'tools':old['tools'],'child_command':child,'guard_command':command,
 'historical_original_case_count':1634,'historical_original_pass_count':1629,'historical_original_skips':old['required_skips'],
 'historical_original_case_sequence_sha256':old['required_case_identity_sequence_sha256'],
 'new_case':{'classname':'regression.test_canonical_prepared_refusal','name':'test_public_controller_refuses_unqualified_natural_entries_without_render'},
 'expected_total_collection_count':1635,'expected_outcome':'observed_only_no_PASS_assumption_no_modified_old_tests_or_skips',
 'additional_control_bounds':{'original_inputs':2,'input_seconds_each':4,'target_seconds':6,'model_acquisition_calls':0,'maximum_basic_pitch_workers':2,'maximum_pyin_workers':2,'expected_final_renders':0},
 'source_projection_reference':reference(PROJECTION/'SOURCE-PROPOSAL.json'),
 'source_review_reference':reference(ROOT/'.runtime/canonical128-projection-independent/SOURCE-REVIEW.json'),
 'scope':'Prospective128 isolated source projection plus exact original126 test bodies/config/data/model fixture; genuine public refusal only, not installed canonical execution or natural readiness.'}
manifest_body=encoded(manifest);save(packet/'INTAKE-MANIFEST.json',manifest_body)
payload['INTAKE-MANIFEST.json']=manifest_body
zip_path=OUT/'SOURCE18.zip'
with zipfile.ZipFile(zip_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,b in sorted(payload.items()):z.writestr(name,b)
with zipfile.ZipFile(zip_path) as z:assert z.namelist()==sorted(payload) and z.testzip() is None and all(z.read(n)==b for n,b in payload.items())
original=(PREDECESSOR/'prepare_and_run_once.py').read_text()
helpers=original[original.index('def parents('):original.index('def main():')]
header='''"""One inactive prospective128 full suite plus genuine public refusal; stream originals."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
'''
constants=f"\nROOT=Path('/workspaces/djai-engine')\nMIRROR=Path({MIRROR!r})\nOPERATOR=Path({REMOTE_OPERATOR!r})\nARCHIVE=Path({REMOTE_ARCHIVE!r})\nARCHIVE_BYTES={zip_path.stat().st_size}\nARCHIVE_SHA={digest(zip_path.read_bytes())!r}\nMANIFEST_BYTES={len(manifest_body)}\nMANIFEST_SHA={digest(manifest_body)!r}\nZIP_NAMES={sorted(payload)!r}\n\n"
main=r'''
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--no-jobs-asserted',action='store_true',required=True)
    parser.add_argument('--operator-bytes',type=int,required=True)
    parser.add_argument('--operator-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==OPERATOR and args.archive==ARCHIVE
    python=ROOT/'.venv/bin/python'
    assert Path(sys.executable).resolve()==python.resolve(strict=True)
    held={OPERATOR:hold(OPERATOR,args.operator_bytes,args.operator_sha256),ARCHIVE:hold(ARCHIVE,ARCHIVE_BYTES,ARCHIVE_SHA)}
    with zipfile.ZipFile(io.BytesIO(held[ARCHIVE][1])) as z:
        assert z.namelist()==ZIP_NAMES and len(ZIP_NAMES)==18 and len(set(ZIP_NAMES))==18 and z.testzip() is None
        bodies={n:z.read(n) for n in ZIP_NAMES}
    raw=bodies['INTAKE-MANIFEST.json'];assert (len(raw),hashlib.sha256(raw).hexdigest())==(MANIFEST_BYTES,MANIFEST_SHA)
    plan=json.loads(raw)
    assert plan['schema']=='prospective-canonical128-full-regression-intake-v1'
    assert plan['original_root']==str(ROOT) and plan['mirror_root']==str(MIRROR)
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert len(plan['original_rows'])==324 and len(plan['mirror_rows'])==337 and len(plan['packet_rows'])==17
    assert [r['path'] for r in plan['packet_rows']]==sorted(n for n in ZIP_NAMES if n!='INTAKE-MANIFEST.json')
    for row in plan['packet_rows']:
        b=bodies[row['path']];assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256'])
    for prefix,count in (('src/djai',116),('tests',126),('scripts',53)):
        assert len(plan['original_membership'][prefix])==count and members(ROOT,prefix)==plan['original_membership'][prefix]
    for row in plan['original_rows']:
        rel=Path(row['path']);assert not rel.is_absolute() and '..' not in rel.parts and rel.as_posix()==row['path']
        assert 0<=row['bytes']<=2*1024**2
        held[ROOT/rel]=hold(ROOT/rel,row['bytes'],row['sha256'])
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
    environment.update(plan['environment'])
    assert os.environ.get('PATH')==plan['tool_probe_inherited_PATH']
    selected_tools={}
    for name in ('ffmpeg','ffprobe'):
        local=ROOT/'.runtime/ffmpeg'/name
        selected=str(local) if local.exists() else shutil.which(name)
        assert selected is not None;selected_tools[name]=Path(selected)
    environment['PATH']=os.pathsep.join(list(dict.fromkeys(str(p.parent) for p in selected_tools.values()))+[environment.get('PATH','')])
    aliases={}
    for name in ('ffmpeg','ffprobe','node'):
        selected=Path(shutil.which(name,path=environment['PATH']))
        resolved=selected.resolve(strict=True);row=plan['tools'][name]
        assert str(selected)==row['selected'] and str(resolved)==row['resolved']
        assert 0<row['bytes']<=16*1024**2
        aliases[selected]=(fields(selected.lstat()),str(resolved))
        held[resolved]=hold(resolved,row['bytes'],row['sha256'])
    assert not os.path.lexists(MIRROR),'One-use prospective source mirror exists; no overwrite/replay'
    parents(MIRROR.parent);MIRROR.mkdir();mirror_owner=parents(MIRROR)
    copied={}
    for row in plan['mirror_rows']:
        rel=Path(row['path']);assert not rel.is_absolute() and '..' not in rel.parts and rel.as_posix()==row['path']
        b=bodies[row['path']] if row['source_kind']=='sealed_packet' else held[ROOT/rel][1]
        assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256'])
        target=MIRROR/rel;target.parent.mkdir(parents=True,exist_ok=True)
        copied[target]=publish(target,b)
    copied[MIRROR/'INTAKE-MANIFEST.json']=publish(MIRROR/'INTAKE-MANIFEST.json',raw)
    runtime=MIRROR/'.runtime';runtime.mkdir(exist_ok=False);(runtime/'temp').mkdir()
    junit=runtime/'tests.xml'
    child=[str(python),'-B','-m','pytest','-q','-vv','-p','no:cacheprovider','--basetemp='+str(runtime/'pytest-work'),'--junitxml='+str(junit),'tests','regression/test_canonical_prepared_refusal.py']
    command=[str(python),'-B',str(MIRROR/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',*child]
    assert child==plan['child_command'] and command==plan['guard_command']
    assert environment['PYTHONPATH']==str(MIRROR/'src') and environment['OMP_NUM_THREADS']==environment['MKL_NUM_THREADS']==environment['OPENBLAS_NUM_THREADS']=='2'
    def reprove():
        assert parents(MIRROR)==mirror_owner
        for prefix in ('src/djai','tests','scripts'):
            assert members(ROOT,prefix)==plan['original_membership'][prefix]
            assert members(MIRROR,prefix)==plan['mirror_membership'][prefix]
        assert members(MIRROR,'regression')==['regression/test_canonical_prepared_refusal.py']
        for selected,original in aliases.items():assert (fields(selected.lstat()),str(selected.resolve(strict=True)))==original
        for name in ('ffmpeg','ffprobe','node'):assert shutil.which(name,path=environment['PATH'])==plan['tools'][name]['selected']
        prove(held);prove(copied)
    copied[runtime/'DISPATCH.json']=publish(runtime/'DISPATCH.json',encode({'schema':'prospective-canonical128-full-regression-dispatch-v1',
        'command':command,'limits':plan['limits'],'manifest_sha256':MANIFEST_SHA,'source_zip_sha256':ARCHIVE_SHA,
        'canonical_source_members':116,'prospective_source_members':128,'original_test_members':126,'distinct_new_tests':1,
        'root_no_jobs_asserted':args.no_jobs_asserted,'scope':plan['scope'],'qualification_claimed':False}))
    reprove()
    completed=subprocess.run(command,cwd=MIRROR,env=environment,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    copied[runtime/'guard-parent-stdout.txt']=publish(runtime/'guard-parent-stdout.txt',completed.stdout)
    copied[runtime/'guard-parent-stderr.txt']=publish(runtime/'guard-parent-stderr.txt',completed.stderr)
    lines=completed.stdout.decode('utf-8').strip().splitlines();assert len(lines)==1
    result_path=Path(lines[0]);assert result_path.parent.parent==runtime/'verification' and result_path.name=='result.json'
    assert re.fullmatch('guarded-[0-9a-f]{32}',result_path.parent.name)
    metadata={};records=[];omissions=[]
    def retain(path,name,limit=4*1024**2):
        assert name not in metadata and len(metadata)<31
        proof=capture(path,limit)
        if path in copied:assert proof==copied[path]
        else:copied[path]=proof
        metadata[name]=proof[1];records.append({'archive_member':name,'original_reference':{'path':str(path),'bytes':proof[2],'sha256':proof[3]},'original_physical':proof[0]})
    def optional(path,name,limit=4*1024**2):
        if os.path.lexists(path):retain(path,name,limit)
        else:omissions.append({'path':str(path),'reason':'original_producer_did_not_publish_leaf'})
    retain(result_path,'guard/result.json')
    result=json.loads(metadata['guard/result.json']);assert result['command']==child and result['limits']==plan['limits']
    assert (result['status']=='complete' and result.get('returncode')==completed.returncode==0) or (result['status']=='failed' and completed.returncode==1)
    flat={str(MIRROR/r['path']):r['sha256'] for r in plan['mirror_rows'] if r['path'].startswith('src/djai/') and len(Path(r['path']).parts)==3 and r['path'].endswith('.py')}
    assert len(flat)==116
    if 'source_hashes_at_launch' in result:assert result['source_hashes_at_launch']==flat
    else:assert result['status']=='failed'
    for leaf in ('stdout.txt','stderr.txt'):optional(result_path.parent/leaf,'guard/'+leaf)
    optional(junit,'tests.xml',16*1024**2)
    counts=None;comparison=None
    if 'tests.xml' in metadata:
        cases=list(ET.fromstring(metadata['tests.xml']).iter('testcase'))
        ids=[{'classname':c.get('classname'),'name':c.get('name')} for c in cases]
        assert len({(x['classname'],x['name']) for x in ids})==len(ids)
        counts={'tests':len(cases),'failed':sum(c.find('failure') is not None for c in cases),'errors':sum(c.find('error') is not None for c in cases),'skipped':sum(c.find('skipped') is not None for c in cases)}
        counts['passed']=counts['tests']-counts['failed']-counts['errors']-counts['skipped']
        old_ids=[(x['classname'],x['name']) for x in ids if x!=plan['new_case']]
        old_hash=hashlib.sha256(json.dumps(old_ids,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
        comparison={'original_case_count':len(old_ids),'original_case_sequence_matches':old_hash==plan['historical_original_case_sequence_sha256'],'new_case_count':ids.count(plan['new_case']),
            'observed_skips':[{'classname':c.get('classname'),'name':c.get('name'),'message':c.find('skipped').get('message')} for c in cases if c.find('skipped') is not None],
            'failure_ids':[ids[i] for i,c in enumerate(cases) if c.find('failure') is not None or c.find('error') is not None]}
    if result['status']=='complete':
        assert completed.returncode==0 and result['source_inventory_unchanged'] is True
        for name in ('stdout','stderr'):assert hashlib.sha256(metadata['guard/'+name+'.txt']).hexdigest()==result[name+'_sha256']
    control=runtime/'public-refusal-regression'
    optional(control/'OBSERVATION.json','refusal/OBSERVATION.json')
    optional(control/'REACHED.json','refusal/REACHED.json')
    if 'refusal/OBSERVATION.json' in metadata:
        observed=json.loads(metadata['refusal/OBSERVATION.json']);state=observed['controller_state'];job=Path(state['output_directory'])
        assert job.parent==control/'jobs' and re.fullmatch('ui-job-[0-9a-f]{32}',job.name)
        for leaf in ('controller-result.json','worker-launch.json','cli-result.json','cli-error.log'):optional(job/leaf,'controller/'+leaf)
        if metadata.get('controller/cli-result.json'):
            try:core=json.loads(metadata['controller/cli-result.json'])
            except (ValueError,UnicodeError):core=None
            if isinstance(core,dict) and isinstance(core.get('manifest_path'),str):
                manifest=Path(core['manifest_path']);assert manifest.parent.parent==job/'worker' and re.fullmatch('mix-job-[0-9a-f]{32}',manifest.parent.name) and manifest.name=='result.json'
                retain(manifest,'core/result.json');assert json.loads(metadata['core/result.json'])==core
                for leaf in ('request.json','planning.json'):optional(manifest.parent/leaf,'core/'+leaf)
                optional(manifest.parent/'prepared-entry/unsupported.json','core/unsupported.json')
                for i,path in enumerate(core.get('map_paths',[])):
                    assert i<2;path=Path(path);assert path.is_relative_to(manifest.parent)
                    retain(path,'core/map-'+str(i)+'.json')
                for i,item in enumerate(core.get('automatic_analysis',[])):
                    assert i<2;path=Path(item['closure']['manifest_path']);assert path.is_relative_to(manifest.parent)
                    retain(path,'core/automatic-'+str(i)+'.json')
    reprove()
    terminal=runtime/'TERMINAL.json'
    copied[terminal]=publish(terminal,encode({'schema':'prospective-canonical128-full-regression-terminal-v1','guard_returncode':completed.returncode,
        'guard_status':result['status'],'observed_counts':counts,'original_suite_comparison':comparison,
        'canonical_original_rows_reproved':324,'prospective_rows_reproved':337,'canonical_source_members':116,'prospective_source_members':128,
        'original_test_members':126,'new_test_members':1,'recursive_membership_reproved':True,'qualification_claimed':False}),completion=True)
    try:
        for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):retain(runtime/leaf,'operator/'+leaf)
        collection={'schema':'prospective-canonical128-full-regression-original-stream-v1','original_records':records,'original_omissions':omissions,
            'guard_status_as_recorded':result['status'],'operator_returncode':completed.returncode,'source_manifest_reference':{'path':str(MIRROR/'INTAKE-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
            'source_postflight':{'canonical_rows':324,'prospective_rows':337,'canonical_source_members':116,'prospective_source_members':128,'original_test_members':126,'new_test_members':1,'errors':[]},
            'media_or_model_bodies_collected':False,'qualification_claimed':False}
        metadata['COLLECTION.json']=encode(collection)
        assert len(metadata)<=32 and sum(map(len,metadata.values()))<=32*1024**2
        reprove();buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,b in metadata.items():z.writestr(name,b)
        packed=buffer.getvalue()
        with zipfile.ZipFile(io.BytesIO(packed)) as z:assert z.namelist()==list(metadata) and z.testzip() is None and all(z.read(n)==b for n,b in metadata.items())
        assert len(packed)<=32*1024**2
        digest=hashlib.sha256(packed).hexdigest();reprove()
        print('CANONICAL128_FULL_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
        text=base64.b64encode(packed).decode('ascii')
        for offset in range(0,len(text),65536):print(text[offset:offset+65536],flush=True)
        reprove();print('CANONICAL128_FULL_METADATA_END '+str(len(packed))+' '+digest,flush=True);reprove()
    except BaseException as primary:
        try:
            if physical(terminal)==copied[terminal][0]:terminal.unlink()
        except BaseException as secondary:primary.add_note('Terminal original-owner cleanup also failed: '+repr(secondary))
        raise
    return completed.returncode


if __name__=='__main__':raise SystemExit(main())
'''
operator=(header+constants+helpers+main).encode();ast.parse(operator);save(OUT/'dispatch_once.py',operator)
old_ast=ast.parse(original);new_ast=ast.parse(operator)
old_helpers={n.name:ast.dump(n,include_attributes=False) for n in old_ast.body if isinstance(n,ast.FunctionDef) and n.name!='main'}
new_helpers={n.name:ast.dump(n,include_attributes=False) for n in new_ast.body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert old_helpers==new_helpers and len(old_helpers)==10
proposal={'schema':'prospective-canonical128-full-regression-source-proposal-v1','status':'held_source_only_requires_peer_and_actual',
 'attempt':ATTEMPT,'candidate_root':MIRROR,'source_projection_reference':reference(PROJECTION/'SOURCE-PROPOSAL.json'),
 'predecessor_operator_reference':reference(PREDECESSOR/'prepare_and_run_once.py'),'predecessor_manifest_reference':reference(PREDECESSOR/'INTAKE-MANIFEST.json'),
 'candidate_archive_reference':reference(zip_path),'command_manifest_reference':reference(packet/'INTAKE-MANIFEST.json'),'operator_reference':reference(OUT/'dispatch_once.py'),
 'new_test_reference':reference(OUT/'test_canonical_prepared_refusal.py'),
 'exact_reused_helper_ASTs':sorted(old_helpers),'original_permanent_test_files_unchanged':126,'original_source_rows_held':324,'prospective_copied_rows':337,
 'prospective_production_members':128,'source_override_targets':16,'distinct_new_test_files':1,'source_archive_members':18,
 'original_cases_historical':1634,'historical_passes':1629,'historical_skips':5,'new_cases':1,'expected_collection_total':1635,
 'outcome_policy':'No test edits, xfail, selection skips or PASS presumption. Collect failures and compare original identity sequence/skip reasons. Existing positive pilot tests may expose deliberate policy conflicts.',
 'model_scope':'Original Basic Pitch model and fixture metadata retained to preserve existing real-model tests. New two4-second original refusal case uses ordinary installed registry discovery: up to2 Basic Pitch+2 checkpoint-free pYIN; other learned models are absent in the exact mirror. No forced branch outcome, provider/lifecycle/analyzer monkeypatch or acquisition.',
 'test_scope':'Actual MixController->unchanged worker->create_mix->default natural refusal, genuine original reports, same600 grant, recursive128 archive, verified cleanup, no playable render. Distinct control uses no private TEST overlay.',
 'source_proof_scope':'Unchanged guard proves116 flat modules only; operator separately holds/reproves all337 prospective rows and recursive128 membership before/after, alongside original324 ROOT rows.',
 'metadata_scope':{'same_SSH_stream':True,'frame':'CANONICAL128_FULL_METADATA_BEGIN/END','maximum_members':32,'maximum_total_bytes':32*1024**2,'maximum_XML_bytes':16*1024**2,'ordinary_leaf_bytes':4*1024**2,'media_or_models_collected':False,'failures_preserved':True},
 'limits':old['limits'],'CPU_threads':2,'root_only_cwd':'/workspaces/djai-engine',
 'root_only_invocation':[python,'-I','-B',REMOTE_OPERATOR,'--archive',REMOTE_ARCHIVE,'--no-jobs-asserted','--operator-bytes',str(len(operator)),'--operator-sha256',digest(operator)],
 'transport':[{'local':reference(OUT/'dispatch_once.py'),'remote':REMOTE_OPERATOR},{'local':reference(zip_path),'remote':REMOTE_ARCHIVE}],
 'canonical_mutations':False,'author_tests_models_cloud_imports':False,'natural_customer_positive_acceptance':False}
save(OUT/'SOURCE-PROPOSAL.json',encoded(proposal))
print(json.dumps({'proposal':reference(OUT/'SOURCE-PROPOSAL.json'),'operator':reference(OUT/'dispatch_once.py'),'archive':reference(zip_path),'manifest':reference(packet/'INTAKE-MANIFEST.json')}))
