"""Read-only qualification of one exact prepared-public7 metadata stream."""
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
OWN=ROOT/'.runtime/prepared-public7-stream-independent'
CLOUD='/workspaces/djai-engine'
ATTEMPT='4f264bf91436416c9da4afed088eee0b'
FAMILY='/tmp/djai-prepared-public-route-'+ATTEMPT
BASE='/tmp/djai-guarded-temp/prepared-public-'+ATTEMPT
SOURCE=ROOT/'.runtime/prepared-entry-public-integration-successor'
PINS={
    'freeze':(SOURCE/'SOURCE-FREEZE.json',104190,'38012486ac6eb8efbffc52ed2eeb334424691acd3d9958e7cd6025c597205419'),
    'command':(SOURCE/'COMMAND-MANIFEST.json',3713,'e25e49116f0e30878cdab13e8bf3982bd55e9989255326c1ea7b3f3d844a3317'),
    'operator':(ROOT/'.runtime/prepared-entry-public-seven-controls-stream-successor/dispatch_once.py',18506,'9392d54fbd90d1297a0642e22f043db2e2a4b80cdd4be24281a74eef8fcc64d4'),
    'guard':(ROOT/'.runtime/run_guarded_check_tmp.py',5784,'3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd'),
    'tests':(SOURCE/'tests/test_prepared_public_route.py',27361,'bbb3b5dfcf996f1caa3a87ee5963caa6b3dac1e5e7b6b4287f5088ebdfc84447'),
}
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

def inspect(stdout,stderr,ssh_returncode):
    report={'schema':'prepared-public7-stream-independent-review-v1','status':'not_qualified',
        'ssh_returncode':ssh_returncode,'transport':{'stdout':ref(stdout,read(stdout)),'stderr':ref(stderr,read(stderr))},
        'canonical_activation':False,'connected_controller_worker_acceptance':False,
        'natural_or_artistic_acceptance':False,'five_six_seven_bar_coverage':False,'measured_wet_effect_tail_acceptance':False}
    problem=[]
    def require(condition,message):
        if not condition:problem.append(message)
    raw=read(stdout)
    text=raw.decode('utf-16') if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else raw.decode('utf-8-sig')
    lines=text.splitlines()
    begins=[i for i,s in enumerate(lines) if s.startswith('PREPARED_PUBLIC7_METADATA_BEGIN')]
    ends=[i for i,s in enumerate(lines) if s.startswith('PREPARED_PUBLIC7_METADATA_END')]
    assert len(begins)==len(ends)==1,'Need one complete unique metadata frame.'
    start,end=begins[0],ends[0];assert start<end and start==1 and end==len(lines)-1
    pattern=r'PREPARED_PUBLIC7_METADATA_(BEGIN|END) ([0-9]+) ([0-9a-f]{64})'
    begin=re.fullmatch(pattern,lines[start]);finish=re.fullmatch(pattern,lines[end])
    assert begin and finish and begin.group(1)=='BEGIN' and finish.group(1)=='END'
    assert begin.groups()[1:]==finish.groups()[1:]
    size=int(begin.group(2));digest=begin.group(3);assert 0<size<=16*1024**2
    encoded=lines[start+1:end];assert encoded and all(re.fullmatch('[A-Za-z0-9+/=]+',x) and len(x)<=65536 for x in encoded)
    assert all(len(x)==65536 for x in encoded[:-1])
    joined=''.join(encoded);packed=base64.b64decode(joined,validate=True)
    assert base64.b64encode(packed).decode()==joined and (len(packed),sha(packed))==(size,digest)
    summary=parse(lines[0]);assert summary['candidate_root']==FAMILY
    report['stream_archive']={'bytes':size,'sha256':digest,'strict_base64':True,'matching_unique_footer':True}
    source_raw={key:pinned(*values) for key,values in PINS.items()}
    freeze=parse(source_raw['freeze']);plan=parse(source_raw['command'])
    assert freeze['row_count']==356 and len(freeze['owned_files'])==42 and len(freeze['external_files'])==314
    assert len(freeze['production_members'])==116 and len(freeze['permanent_test_members'])==126 and len(freeze['script_members'])==53
    assert plan['attempt']==ATTEMPT and plan['expected_count']==7 and plan['canonical_activation'] is False and plan['natural_or_product_acceptance'] is False
    for row in freeze['owned_files']+freeze['external_files']:
        pinned(ROOT/safe_name(row['path']),row['bytes'],row['sha256'])
    for folder,key in [('src/djai','production_members'),('tests','permanent_test_members'),('scripts','script_members')]:
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))==freeze[key]
    report['source_references']={key:ref(PINS[key][0],value) for key,value in source_raw.items()}
    metadata={}
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        infos=archive.infolist();names=archive.namelist()
        assert len(names)==len(set(names))<=32 and names[-1]=='COLLECTION.json'
        assert sum(i.file_size for i in infos)<=16*1024**2
        for info in infos:
            safe_name(info.filename);assert not info.is_dir() and not info.flag_bits&1 and info.file_size<=4*1024**2
            assert stat.S_IFMT(info.external_attr>>16) in (0,stat.S_IFREG)
            assert info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
            metadata[info.filename]=archive.read(info)
        assert archive.testzip() is None
    collection=parse(metadata['COLLECTION.json'])
    assert collection['schema']=='prepared-public7-original-metadata-stream-v1'
    assert collection['counts_not_inferred'] is True and collection['qualification_claimed'] is False and collection['media_or_model_bodies_collected'] is False
    records=collection['original_records'];assert [r['archive_member'] for r in records]==names[:-1]
    assert len({r['original_reference']['path'] for r in records})==len(records)
    refs={r['archive_member']:r['original_reference'] for r in records}
    for row in records:
        name=row['archive_member'];reference=row['original_reference'];physical=row['original_physical']
        assert (reference['bytes'],reference['sha256'])==(len(metadata[name]),sha(metadata[name]))
        assert isinstance(physical,list) and len(physical)==8 and all(type(x) is int for x in physical[:7])
        assert stat.S_ISREG(physical[2]) and physical[3]==1 and physical[4]==reference['bytes']
        ancestors=physical[7];expected=[str(p) for p in PurePosixPath(reference['path']).parents]
        assert [r[0] for r in ancestors]==expected and all(len(r)==4 and stat.S_ISDIR(r[3]) for r in ancestors)
    guard=parse(metadata['guard/result.json']);directory=guard['output_directory']
    assert re.fullmatch('/tmp/djai-guarded-verification/guarded-[0-9a-f]{32}',directory)
    expected_paths={'guard/result.json':directory+'/result.json',
        'guard/stdout.txt':directory+'/stdout.txt','guard/stderr.txt':directory+'/stderr.txt',
        'tests.xml':BASE+'.xml',**{'operator/'+leaf:FAMILY+'/execution/'+leaf for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt')}}
    bass=[n for n in names if n.startswith('observations/')]
    assert bass==['observations/bass-handoff-'+str(i)+'.json' for i in range(len(bass))] and len(bass)<=8
    expected_order=['guard/result.json']+[n for n in ('guard/stdout.txt','guard/stderr.txt','tests.xml') if n in metadata]+bass+['operator/'+n for n in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt')]+['COLLECTION.json']
    assert names==expected_order
    for name,path in expected_paths.items():
        if name in refs:assert refs[name]['path']==path
    for name in bass:
        path=PurePosixPath(refs[name]['path']);relative=path.relative_to(BASE)
        assert len(relative.parts)>=2 and re.fullmatch(r'(input-order|reordered)[0-9]+',relative.parts[0])
        assert re.fullmatch(r'bass-handoff-[0-9]+\.json',relative.name)
    omissions=collection['original_omissions'];assert all(set(x)=={'path','reason'} for x in omissions)
    assert len({x['path'] for x in omissions})==len(omissions)
    expected_omissions=[]
    for name in ('guard/stdout.txt','guard/stderr.txt','tests.xml'):
        if name not in metadata:expected_omissions.append({'path':expected_paths[name],'reason':'original_test_process_did_not_publish_junit' if name=='tests.xml' else 'original_guard_did_not_publish_leaf'})
    assert omissions==expected_omissions
    dispatch=parse(metadata['operator/DISPATCH.json']);terminal=parse(metadata['operator/TERMINAL.json'])
    assert dispatch['schema']=='prepared-public7-dispatch-v1' and dispatch['status']=='prepared_before_guard'
    assert dispatch['root_no_jobs_asserted'] is True and dispatch['qualification_claimed'] is False
    assert terminal['schema']=='prepared-public7-terminal-v1' and terminal['status']=='closed_guard_returned' and terminal['qualification_claimed'] is False
    assert terminal['case_counts_not_inferred'] is True
    assert summary['terminal_bytes']==len(metadata['operator/TERMINAL.json']) and summary['terminal_sha256']==sha(metadata['operator/TERMINAL.json'])
    assert dispatch['command']==plan['guard_argv'] and guard['command']==plan['child_argv'] and dispatch['limits']==guard['limits']==plan['limits']
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert plan['environment']['OMP_NUM_THREADS']==plan['environment']['MKL_NUM_THREADS']==plan['environment']['OPENBLAS_NUM_THREADS']=='2'
    for obj in (dispatch,collection):
        assert obj['source_freeze_reference']=={'path':FAMILY+'/SOURCE-FREEZE.json','bytes':PINS['freeze'][1],'sha256':PINS['freeze'][2]}
        assert obj['source_manifest_reference']=={'path':FAMILY+'/COMMAND-MANIFEST.json','bytes':PINS['command'][1],'sha256':PINS['command'][2]}
    assert dispatch['source_zip_reference']=={'path':'/tmp/prepared-public7-source-'+ATTEMPT+'.zip','bytes':198067,'sha256':'80ed233e3cc17febd411fde09053ca38a7c2916b53b1f3042ae8bc5fbb9d17b3'}
    post={'rows':356,'production_members':116,'permanent_members':126,'script_members':53,'errors':[]}
    assert terminal['source_postflight']==collection['source_postflight']==post
    assert collection['guard_status_as_recorded']==guard['status'] and collection['guard_returncode_as_recorded']==guard.get('returncode')
    assert summary['guard_returncode']==terminal['returncode']==collection['operator_returncode']
    assert metadata['operator/guard-parent-stdout.txt'].decode().splitlines()==[directory+'/result.json']
    require(ssh_returncode==0,'SSH command did not close successfully.')
    require(summary['guard_returncode']==0 and guard.get('returncode')==0 and guard['status']=='complete','Original guard did not complete successfully.')
    require(guard.get('source_inventory_unchanged') is True,'Guard source inventory did not close unchanged.')
    expected_flat={CLOUD+'/'+r['path']:r['sha256'] for r in freeze['external_files'] if PurePosixPath(r['path']).parent==PurePosixPath('src/djai') and r['path'].endswith('.py')}
    require(guard.get('source_hashes_at_launch')==expected_flat,'Original guard flat production inventory differs or is absent.')
    for name in ('stdout','stderr'):
        key='guard/'+name+'.txt'
        require(key in metadata and guard.get(name+'_sha256')==sha(metadata.get(key,b'')),'Guard '+name+' closure hash missing or different.')
    require(finite(guard.get('elapsed_seconds')) and 0<=guard['elapsed_seconds']<=600,'Guard elapsed time is absent or exceeds cap.')
    require(finite(guard.get('peak_process_tree_rss_mib')) and 0<=guard['peak_process_tree_rss_mib']<=3072,'Guard peak memory is absent or exceeds cap.')
    require(finite(guard.get('minimum_sampled_available_memory_mib')) and guard['minimum_sampled_available_memory_mib']>=256,'Guard available-memory floor is absent or breached.')
    cases=[];headers=[]
    if 'tests.xml' in metadata:
        xml=metadata['tests.xml'];assert b'<!DOCTYPE' not in xml.upper() and b'<!ENTITY' not in xml.upper()
        tree=ET.fromstring(xml);assert tree.tag in ('testsuites','testsuite')
        suites=[tree] if tree.tag=='testsuite' else list(tree)
        assert all(s.tag=='testsuite' for s in suites)
        for suite in suites:
            local=[]
            for case in suite.findall('testcase'):
                outcome=[x.tag for x in case if x.tag in ('failure','error','skipped')];assert len(outcome)<=1
                record={'classname':case.attrib.get('classname'),'name':case.attrib.get('name'),'outcome':outcome[0] if outcome else 'passed','seconds':case.attrib.get('time')}
                if outcome:record['diagnostic']='\n'.join((x.attrib.get('message','')+'\n'+(x.text or '')) for x in case if x.tag in outcome)[:16000]
                local.append(record);cases.append(record)
            count={'tests':len(local),'failures':sum(x['outcome']=='failure' for x in local),'errors':sum(x['outcome']=='error' for x in local),'skipped':sum(x['outcome']=='skipped' for x in local)}
            assert all(int(suite.attrib[k])==v for k,v in count.items()),'JUnit suite counters do not match actual cases.'
            headers.append(count)
    counts={'tests':len(cases),'passed':sum(x['outcome']=='passed' for x in cases),'failed':sum(x['outcome']=='failure' for x in cases),'errors':sum(x['outcome']=='error' for x in cases),'skipped':sum(x['outcome']=='skipped' for x in cases)}
    require([{'classname':x['classname'],'name':x['name']} for x in cases]==plan['expected_cases'],'Exact seven ordered test identities were not retained.')
    require(counts=={'tests':7,'passed':7,'failed':0,'errors':0,'skipped':0},'Seven controls did not all pass without skips.')
    if counts=={'tests':7,'passed':7,'failed':0,'errors':0,'skipped':0}:
        for x in plan['expected_cases']:
            require((x['name']+' PASSED').encode() in metadata.get('guard/stdout.txt',b''),'Verbose stdout lacks pass for '+x['name'])
    bass_results=[];families={}
    for name in bass:
        value=parse(metadata[name]);assert value['status']=='observed_before_assertions' and value['natural_isolation_claim'] is False
        rows=value['records'];assert len(rows)==4
        okay=True
        for row in rows:
            assert set(row)=={'prepared_bass_amplitude','observed_ratio','required_smoothstep_bounds','linear_counterfactual_bounds','bands_disjoint'}
            required=row['required_smoothstep_bounds'];linear=row['linear_counterfactual_bounds'];ratio=row['observed_ratio']
            assert len(required)==len(linear)==2 and all(finite(v) for v in required+linear) and finite(row['prepared_bass_amplitude'])
            disjoint=required[1]<linear[0] or linear[1]<required[0]
            okay=okay and required[0]<=required[1] and linear[0]<=linear[1] and row['prepared_bass_amplitude']>.001 and row['bands_disjoint'] is True and disjoint and finite(ratio) and required[0]<=ratio<=required[1]
        relative=PurePosixPath(refs[name]['path']).relative_to(BASE);family=relative.parts[0]
        families.setdefault(family,[]).append(relative.name)
        bass_results.append({'archive_member':name,'original_reference':refs[name],'all_four_observed_smoothstep_ratios_pass':okay,'recorded_values':value})
        require(okay,'A retained bass handoff observation fails the recorded smoothstep bounds.')
    require(len(bass)==4 and len(families)==2 and sorted(re.sub(r'[0-9]+$','',k) for k in families)==['input-order','reordered'] and all(sorted(v)==['bass-handoff-0.json','bass-handoff-1.json'] for v in families.values()),'All four expected bass observations across both positive renders were not retained.')
    require(not omissions,'Producer reported original metadata omissions.')
    report.update(qualification_failures=problem,counts=counts,cases=cases,junit_suite_headers=headers,bass_observations=bass_results,
        original_cloud_records=refs,original_omissions=omissions,guard=guard,terminal=terminal,
        source_audit={'local_literal_rows_rehashed':356,'local_production_members':116,'local_permanent_test_members':126,'local_script_members':53,
            'guard_flat_production_rows':len(expected_flat),'guard_flat_launch_hashes_match':guard.get('source_hashes_at_launch')==expected_flat,
            'cloud_full_recursive_original_owner_proof':'Attributed to pinned dispatcher and fixture pre/postflight; not an independent remote reread.',
            'producer_postflight':post},
        CPU_threads={'value':2,'basis':'Pinned command manifest and pinned guard source; not an independent process observation.'},
        scope='Four composed TEST product controls use genuine create_mix with proposed mix_job/prepared_set and canonical dependencies; three proposed controller/worker/context guard controls use controlled process observations. No connected controller/worker, natural observer, artistic quality, canonical activation, 5/6/7-bar or wet-effect tail acceptance.',
        status='qualified_actual_seven_composed_and_software_guard_controls_only' if not problem else 'not_qualified_actual_retained_controls')
    rehold()
    return report,packed

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stdout',type=Path,required=True);p.add_argument('--stderr',type=Path,required=True)
    p.add_argument('--ssh-returncode',type=int,required=True);p.add_argument('--output-name',required=True)
    a=p.parse_args();assert re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}',a.output_name)
    destination=OWN/a.output_name;assert not destination.exists();destination.mkdir()
    report=None
    try:
        report,packed=inspect(a.stdout,a.stderr,a.ssh_returncode)
        write_new(destination/'ORIGINAL-METADATA.zip',packed);rehold()
    except Exception as error:
        report={'schema':'prepared-public7-stream-independent-review-v1','status':'not_qualified_invalid_or_incomplete_evidence',
            'error':{'type':type(error).__name__,'message':str(error)},'ssh_returncode':a.ssh_returncode,
            'transport':{key:ref(path,read(path)) for key,path in [('stdout',a.stdout),('stderr',a.stderr)]},
            'canonical_activation':False,'connected_controller_worker_acceptance':False,'natural_or_artistic_acceptance':False}
    raw=(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    write_new(destination/'REVIEW.json',raw)
    print(json.dumps(ref(destination/'REVIEW.json',raw)),flush=True)
    return 0 if report['status']=='qualified_actual_seven_composed_and_software_guard_controls_only' else 1

if __name__=='__main__':raise SystemExit(main())
