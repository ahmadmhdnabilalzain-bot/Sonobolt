"""Finite stdlib review of the one original connected-controller RED stream."""
import argparse
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile
import xml.etree.ElementTree as ET

ROOT=Path('C:/Users/Opera/Projects/DJAI')
OWN=ROOT/'.runtime/prepared-public-controller-integration-preparation'
FAMILY='/tmp/djai-connected-prepared-red-6b3efb4584e545718a54f1e459381607'
ARCHIVE='/tmp/connected-prepared-red-source-6b3efb4584e545718a54f1e459381607.zip'
PINS={
    'freeze':(OWN/'red/SOURCE-FREEZE.json',89929,'614c4360852ef3985da4b8d83d7fcccc09d0c97f09dd31ec8fc2a1aa47f2fd3a'),
    'command':(OWN/'red/COMMAND-MANIFEST.json',3115,'9b7a8edce681ebb1444bfee54239e1565c82f0e339d6365c247b3fb012174b8c'),
    'operator':(OWN/'operator/dispatch_red_once.py',21876,'ffe983fcd184c0136d397f683b0fc9a013f5aed71867138cf42b976bceecc812'),
    'packet':(OWN/'RED-SOURCE-PACKET.zip',413959,'4ac7f7dbccba709e304beede07b2f980ec5acc3c6c5c236e7bbc75297b14adcc'),
    'guard':(ROOT/'.runtime/run_guarded_check_tmp.py',5784,'3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd')}
HELD={}

def sha(raw):return hashlib.sha256(raw).hexdigest()
def stamp(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(path,maximum=32*1024**2):
    path=Path(path);first=path.lstat()
    assert stat.S_ISREG(first.st_mode) and not path.is_symlink() and first.st_size<=maximum,str(path)
    with path.open('rb') as f:
        assert stamp(os.fstat(f.fileno()))==stamp(first)
        body=f.read(maximum+1)
        assert stamp(os.fstat(f.fileno()))==stamp(first)
    assert len(body)==first.st_size and stamp(path.lstat())==stamp(first)
    record=(stamp(first),len(body),sha(body))
    if path in HELD:assert HELD[path]==record,str(path)
    else:HELD[path]=record
    return body
def ref(path,raw):return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def pinned(path,size,digest):
    raw=read(path);assert (len(raw),sha(raw))==(size,digest),str(path)
    return raw
def pairs_unique(pairs):
    result={}
    for key,value in pairs:
        assert key not in result,'Duplicate JSON key: '+key
        result[key]=value
    return result
def parse(raw):
    return json.loads(raw,object_pairs_hook=pairs_unique,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def finite(value):return type(value) in (int,float) and math.isfinite(value)
def rehold():
    for path in list(HELD):read(path)
def safe_name(name):
    p=PurePosixPath(name)
    assert name and not p.is_absolute() and p.as_posix()==name and '..' not in p.parts and '\\' not in name
    return p
def write_new(path,raw):
    with path.open('xb') as f:
        first=stamp(os.fstat(f.fileno()));assert stat.S_ISREG(first[2]) and first[3]==1
        assert f.write(raw)==len(raw)
        f.flush();os.fsync(f.fileno());last=stamp(os.fstat(f.fileno()))
        assert last[:4]==first[:4] and last[4]==len(raw) and stamp(path.lstat())==last
    assert read(path)==raw and HELD[path][0]==last

def unpack(stdout,destination):
    raw=read(stdout)
    text=raw.decode('utf-16') if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else raw.decode('utf-8-sig')
    lines=text.splitlines();prefix='CONNECTED_PREPARED_RED_METADATA_'
    starts=[i for i,s in enumerate(lines) if s.startswith(prefix+'BEGIN')]
    ends=[i for i,s in enumerate(lines) if s.startswith(prefix+'END')]
    assert len(starts)==len(ends)==1 and starts[0]==1 and ends[0]==len(lines)-1
    start,end=starts[0],ends[0];assert start<end
    pattern=prefix+r'(BEGIN|END) ([0-9]+) ([0-9a-f]{64})'
    first=re.fullmatch(pattern,lines[start]);last=re.fullmatch(pattern,lines[end])
    assert first and last and first.groups()[1:]==last.groups()[1:]
    size=int(first.group(2));assert 0<size<=16*1024**2
    pieces=lines[start+1:end];assert pieces and all(re.fullmatch('[A-Za-z0-9+/=]+',s) and len(s)<=65536 for s in pieces)
    assert all(len(s)==65536 for s in pieces[:-1])
    encoded=''.join(pieces);packed=base64.b64decode(encoded,validate=True)
    assert base64.b64encode(packed).decode()==encoded and (len(packed),sha(packed))==(size,first.group(3))
    summary=parse(lines[0]);assert summary['candidate_root']==FAMILY
    write_new(destination/'ORIGINAL-METADATA.zip',packed)
    metadata={}
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        names=z.namelist();assert len(names)==len(set(names))<=32 and names[-1]=='COLLECTION.json'
        assert sum(i.file_size for i in z.infolist())<=16*1024**2
        for i in z.infolist():
            safe_name(i.filename)
            assert not i.is_dir() and not i.flag_bits&1 and 0<=i.file_size<=4*1024**2
            assert stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG)
            assert i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
            metadata[i.filename]=z.read(i)
        assert z.testzip() is None
    directory=destination/'metadata';directory.mkdir()
    for name,body in metadata.items():
        p=directory/safe_name(name);p.parent.mkdir(parents=True,exist_ok=True);write_new(p,body)
    return summary,packed,metadata

def inspect(summary,packed,data,ssh_returncode):
    problems=[]
    def require(ok,message):
        if not ok:problems.append(message)
    raw={k:pinned(*v) for k,v in PINS.items()};freeze=parse(raw['freeze']);plan=parse(raw['command'])
    assert freeze['schema']=='connected-prepared-controller-red-source-freeze-v1'
    assert plan['expected_count']==1 and freeze['candidate_root']==plan['candidate_root']==FAMILY
    assert len(freeze['candidate_files'])==134 and len(freeze['canonical_external_files'])==314
    for key,base in [('candidate_files',OWN/'red'),('canonical_external_files',ROOT)]:
        for row in freeze[key]:pinned(base/safe_name(row['path']),row['bytes'],row['sha256'])
    for base,prefix,key in [(ROOT,'src/djai','canonical_production_members'),(ROOT,'tests','canonical_permanent_test_members'),
                           (ROOT,'scripts','canonical_script_members'),(OWN/'red','src/djai','candidate_production_members')]:
        assert sorted(p.relative_to(base).as_posix() for p in (base/prefix).rglob('*.py'))==freeze[key]
    collection=parse(data['COLLECTION.json']);records=collection['original_records'];names=list(data)
    assert collection['schema']=='connected-prepared-controller-red-original-metadata-stream-v1'
    assert collection['counts_not_inferred'] is True and collection['qualification_claimed'] is False and collection['media_or_model_bodies_collected'] is False
    assert [r['archive_member'] for r in records]==names[:-1]
    assert len({r['original_reference']['path'] for r in records})==len(records)
    refs={r['archive_member']:r['original_reference'] for r in records}
    for r in records:
        name=r['archive_member'];reference=r['original_reference'];physical=r['original_physical']
        assert (reference['bytes'],reference['sha256'])==(len(data[name]),sha(data[name]))
        assert len(physical)==8 and all(type(v) is int for v in physical[:7]) and stat.S_ISREG(physical[2]) and physical[3]==1 and physical[4]==len(data[name])
        assert [p[0] for p in physical[-1]]==[str(p) for p in PurePosixPath(reference['path']).parents]
        assert all(len(p)==4 and stat.S_ISDIR(p[3]) for p in physical[-1])
    guard=parse(data['guard/result.json']);directory=guard['output_directory']
    assert re.fullmatch('/tmp/djai-guarded-verification/guarded-[0-9a-f]{32}',directory)
    for leaf in ('result.json','stdout.txt','stderr.txt'):assert refs['guard/'+leaf]['path']==directory+'/'+leaf
    assert refs['tests.xml']['path']==FAMILY+'/tests.xml'
    for leaf in ('CONTROL.json','CONNECTED-OBSERVATION.json'):assert refs['control/'+leaf]['path']==FAMILY+'/'+leaf
    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):assert refs['operator/'+leaf]['path']==FAMILY+'/execution/'+leaf
    dispatch=parse(data['operator/DISPATCH.json']);terminal=parse(data['operator/TERMINAL.json'])
    assert dispatch['schema']=='connected-prepared-controller-red-dispatch-v1' and dispatch['status']=='prepared_before_guard'
    assert dispatch['root_no_jobs_asserted'] is True and dispatch['qualification_claimed'] is False
    assert terminal['schema']=='connected-prepared-controller-red-terminal-v1' and terminal['status']=='closed_guard_returned'
    assert terminal['qualification_claimed'] is False and terminal['case_counts_not_inferred'] is True
    assert summary['terminal_bytes']==len(data['operator/TERMINAL.json']) and summary['terminal_sha256']==sha(data['operator/TERMINAL.json'])
    assert dispatch['command']==plan['guard_argv'] and guard['command']==plan['child_argv']
    assert dispatch['limits']==guard['limits']==plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert plan['environment']['OMP_NUM_THREADS']==plan['environment']['MKL_NUM_THREADS']==plan['environment']['OPENBLAS_NUM_THREADS']=='2'
    for obj in (dispatch,collection):
        for key,leaf in [('freeze','SOURCE-FREEZE.json'),('command','COMMAND-MANIFEST.json')]:
            reference_key='source_freeze_reference' if key=='freeze' else 'source_manifest_reference'
            assert obj[reference_key]=={'path':FAMILY+'/'+leaf,'bytes':PINS[key][1],'sha256':PINS[key][2]}
    assert dispatch['source_zip_reference']=={'path':ARCHIVE,'bytes':PINS['packet'][1],'sha256':PINS['packet'][2]}
    post={'canonical_external_rows':314,'candidate_rows':134,'canonical_production_members':116,'canonical_permanent_members':126,'canonical_script_members':53,'candidate_production_members':129,'errors':[]}
    assert collection['source_postflight']==terminal['source_postflight']==post
    assert collection['guard_status_as_recorded']==guard['status'] and collection['guard_returncode_as_recorded']==guard.get('returncode')
    assert summary['guard_returncode']==terminal['returncode']==collection['operator_returncode']
    assert data['operator/guard-parent-stdout.txt'].decode().splitlines()==[directory+'/result.json']
    require(ssh_returncode==summary['guard_returncode']==guard.get('returncode')==1,'Actual SSH/guard/pytest exits did not all equal1.')
    require(guard['status']=='failed' and guard.get('error')=='ValueError: Check command failed; retained stdout/stderr contain diagnostics.','Original guard failure differs from the intended test failure.')
    expected_flat={'/workspaces/djai-engine/'+r['path']:r['sha256'] for r in freeze['canonical_external_files'] if PurePosixPath(r['path']).parent==PurePosixPath('src/djai') and r['path'].endswith('.py')}
    require(guard.get('source_hashes_at_launch')==expected_flat,'Canonical flat guard launch hashes differ.')
    require(finite(guard.get('elapsed_seconds')) and 0<guard['elapsed_seconds']<=600,'Elapsed bound not satisfied.')
    require(finite(guard.get('peak_process_tree_rss_mib')) and 0<guard['peak_process_tree_rss_mib']<=3072,'Memory bound not satisfied.')
    require(finite(guard.get('minimum_sampled_available_memory_mib')) and guard['minimum_sampled_available_memory_mib']>=256,'Available-memory floor not satisfied.')
    xml=data['tests.xml'];assert b'<!DOCTYPE' not in xml.upper() and b'<!ENTITY' not in xml.upper()
    tree=ET.fromstring(xml);assert tree.tag in ('testsuite','testsuites')
    suites=[tree] if tree.tag=='testsuite' else list(tree);cases=[]
    for suite in suites:
        assert suite.tag=='testsuite';local=[]
        for case in suite.findall('testcase'):
            bad=[n for n in case if n.tag in ('failure','error','skipped')];assert len(bad)<=1
            local.append({'classname':case.get('classname'),'name':case.get('name'),'outcome':bad[0].tag if bad else 'passed',
                'diagnostic':('\n'.join((x.get('message','')+'\n'+(x.text or '')) for x in bad))[:16000]})
        assert int(suite.get('tests'))==len(local)
        for field,outcome in [('failures','failure'),('errors','error'),('skipped','skipped')]:assert int(suite.get(field))==sum(c['outcome']==outcome for c in local)
        cases.extend(local)
    require([{'classname':c['classname'],'name':c['name']} for c in cases]==plan['expected_cases'],'Actual case differs from the one original control.')
    counts={'tests':len(cases),'passed':sum(c['outcome']=='passed' for c in cases),'failed':sum(c['outcome']=='failure' for c in cases),'errors':sum(c['outcome']=='error' for c in cases),'skipped':sum(c['outcome']=='skipped' for c in cases)}
    require(counts=={'tests':1,'passed':0,'failed':1,'errors':0,'skipped':0},'Need exactly one assertion failure, zero errors/skips.')
    require(len(cases)==1 and "assert state['status']=='complete_TEST_set'" in cases[0]['diagnostic'] and 'AssertionError' in cases[0]['diagnostic'],'Failure did not reach the intended status assertion.')
    observed=parse(data['control/CONNECTED-OBSERVATION.json']);state=observed['controller_state'];control=parse(data['control/CONTROL.json'])
    assert observed['schema']=='connected-prepared-controller-observation-v1' and observed['natural_acceptance'] is False and observed['canonical_activation'] is False
    require(state['status']=='failed' and state['returncode']==2,'Original controller did not retain failed/worker exit2.')
    require(state.get('error')=={'type':'ValueError','message':'CLI returned an invalid final job result; see the retained logs.'},'Original controller refusal differs.')
    require(state.get('cleanup_complete') is True and state.get('cleanup_state')=='verified' and not state.get('cleanup_error') and not state.get('persistence_error'),'Controller cleanup/persistence did not close.')
    require(observed['original_worker_pid']!=observed['parent_pid'] and type(observed['original_worker_pid']) is int and finite(observed['original_worker_birth']) and observed['original_worker_birth']>0,'Original worker identity missing.')
    job=state['output_directory'];assert re.fullmatch(re.escape(FAMILY)+r'/jobs/ui-job-[0-9a-f]{32}',job)
    for leaf in ('controller-result.json','cli-result.json','cli-error.log','worker-launch.json'):assert refs['controller/'+leaf]['path']==job+'/'+leaf
    assert parse(data['controller/controller-result.json'])==state
    core=parse(data['controller/cli-result.json']);assert parse(data['core/result.json'])==core
    manifest=core['manifest_path'];assert re.fullmatch(re.escape(job)+r'/worker/mix-job-[0-9a-f]{32}/result.json',manifest)
    assert refs['core/result.json']['path']==manifest and refs['core/request.json']['path']==core['request_path']==str(PurePosixPath(manifest).parent/'request.json')
    require(core['status']=='complete_TEST_set' and core['qualification']=='independently_composed_TEST_only' and core['production_activation'] is False,'Genuine core TEST completion is absent or mislabeled.')
    require(core['completed_analyses']==len(core['automatic_analysis'])==len(core['map_paths'])==3,'Core did not finish all three analyses.')
    launch=parse(data['controller/worker-launch.json']);execution=launch['execution']
    assert execution['supervisor_pid']==observed['parent_pid'] and execution['deadline_monotonic']==execution['started_monotonic']+600
    assert execution['memory_mib']==3072 and execution['available_floor_mib']==256
    inventory=execution['implementation']['source_inventory'];assert len(inventory)==129 and len({r['archive_path'] for r in inventory})==129
    originals={r['path']:r for r in freeze['candidate_files']}
    for row in inventory:
        expected=originals['src/djai/'+row['name']]
        assert row['path']==FAMILY+'/src/djai/'+row['name'] and row['sha256']==expected['sha256']
    authority=launch['private_prepared_control'];assert authority['descriptor']==control
    control_ref=refs['control/CONTROL.json'];original=authority['originals'][0]
    assert {k:original[k] for k in ('path','bytes','sha256')}==control_ref==observed['original_control_reference']
    assert original['physical']==next(r['original_physical'] for r in records if r['archive_member']=='control/CONTROL.json')
    assert control['purpose']=='independently_composed_TEST_only' and control['mix_bars']==8 and control['duration_seconds']==75 and control['natural_acceptance'] is False
    assert launch['paths']==[r['source']['path'] for r in control['rows']]==[FAMILY+'/control-inputs/track-'+str(i)+'.wav' for i in range(3)]
    prepared=core['prepared_entry_policy'];assert prepared['accepted_instrumental_entry_policy'] is False
    for name,row in [('prepared-result.json',prepared['manifest_reference']),('prepared-clock.json',prepared['planning_reference']),('prepared-render.json',prepared['rendered']['manifest_reference'])]:
        assert refs['core/'+name]=={k:row[k] for k in ('path','bytes','sha256')}
    clock=parse(data['core/prepared-clock.json']);render=parse(data['core/prepared-render.json'])
    require(len(clock['prepared_events'])==5 and len(clock['transitions'])==2,'Prepared three-track clock was incomplete.')
    require(core['render']['frames']==3307500 and core['render']['sample_rate_hz']==44100 and core['render']['channels']==2,'Render metadata differs from the original75second stereo scope.')
    expected_order=['guard/result.json','guard/stdout.txt','guard/stderr.txt','tests.xml','control/CONTROL.json','control/CONNECTED-OBSERVATION.json']+['controller/'+s for s in ('controller-result.json','cli-result.json','cli-error.log','worker-launch.json')]+['core/'+s for s in ('result.json','request.json','prepared-result.json','prepared-clock.json','prepared-render.json')]+['operator/'+s for s in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt')]+['COLLECTION.json']
    assert names==expected_order
    require(not collection['original_omissions'],'Producer metadata omissions remain.')
    report={'schema':'connected-prepared-controller-red-actual-review-v1','status':'qualified_actual_intended_status_contract_RED' if not problems else 'not_qualified_intended_RED',
        'qualification_failures':problems,'counts':counts,'cases':cases,'guard':guard,'controller_state':state,'core_status':core['status'],
        'worker_returncode':state['returncode'],'canonical_activation':False,'connected_route_fixed':False,'natural_or_artistic_acceptance':False,
        'stream_archive':{'bytes':len(packed),'sha256':sha(packed)},'source_references':{k:ref(PINS[k][0],v) for k,v in raw.items()},
        'original_cloud_records':refs,'source_audit':{'local_rehashed_rows':448,'producer_postflight':post,
            'cloud_full_owner_proof':'Attributed to pinned dispatcher and test finally; local metadata review does not independently reread cloud sources.',
            'failed_guard_source_inventory_unchanged_not_claimed':True},
        'scope':'One actual proposed-controller -> genuine worker -> create_mix composed TEST status-contract failure. No GREEN pass, natural music acceptance, or canonical activation. Render metadata observed; audio bodies not collected.'}
    rehold();return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stdout',type=Path,required=True);p.add_argument('--stderr',type=Path,required=True)
    p.add_argument('--ssh-returncode',type=int,required=True);p.add_argument('--output-name',required=True);a=p.parse_args()
    assert re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}',a.output_name)
    destination=OWN/a.output_name;destination.mkdir(exist_ok=False)
    transport={key:ref(path,read(path)) for key,path in [('stdout',a.stdout),('stderr',a.stderr)]}
    try:
        summary,packed,data=unpack(a.stdout,destination);report=inspect(summary,packed,data,a.ssh_returncode)
    except Exception as error:
        report={'schema':'connected-prepared-controller-red-actual-review-v1','status':'not_qualified_invalid_or_incomplete_evidence',
            'error':{'type':type(error).__name__,'message':str(error)},'canonical_activation':False,'connected_route_fixed':False,'natural_or_artistic_acceptance':False}
    report.update(transport=transport,ssh_returncode=a.ssh_returncode);rehold()
    raw=(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n').encode();write_new(destination/'REVIEW.json',raw);rehold()
    print(json.dumps(ref(destination/'REVIEW.json',raw)),flush=True);rehold()
    return 0 if report['status']=='qualified_actual_intended_status_contract_RED' else 1

if __name__=='__main__':raise SystemExit(main())
