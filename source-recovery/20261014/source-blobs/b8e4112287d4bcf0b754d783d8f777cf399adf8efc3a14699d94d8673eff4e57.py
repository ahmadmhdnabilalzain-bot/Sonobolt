"""Independent stdlib-only inspection of already retained original CI archives."""
from pathlib import Path, PurePosixPath
import hashlib
import io
import json
import os
import stat
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
OUT = ROOT / '.runtime/ci799b-actual-independent'
HEAD = '799b02783963bfb45860f9eb19f8088c885f9ec9'
RUN = 38037876634
INT = 38038773490
LEDGER = {}

def sha(body):
    return hashlib.sha256(body).hexdigest()

def hold(path):
    path = Path(path)
    a = path.lstat()
    assert stat.S_ISREG(a.st_mode) and not path.is_symlink()
    body = path.read_bytes()
    b = path.lstat()
    owner = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns)
    assert owner(a) == owner(b) and len(body) == a.st_size
    LEDGER[str(path)] = (owner(a), sha(body))
    return body

def reference(path):
    b = hold(path)
    return dict(path=str(path), bytes=len(b), sha256=sha(b))

def load_scope(folder, runid, count):
    metadata = {name: json.loads(hold(folder/(name+'.json'))) for name in ['RUN','JOBS','CHECKS','ARTIFACTS','RETAINED']}
    run, jobs, checks, artifacts, retained = [metadata[k] for k in ['RUN','JOBS','CHECKS','ARTIFACTS','RETAINED']]
    assert (run['id'],run['head_sha'],run['run_attempt'],run['status'],run['conclusion']) == (runid,HEAD,1,'completed','success')
    assert artifacts['total_count'] == len(artifacts['artifacts']) == count
    assert jobs['total_count'] == len(jobs['jobs'])
    for j in jobs['jobs']:
        assert (j['run_id'],j['head_sha'],j['run_attempt'],j['status']) == (runid,HEAD,1,'completed')
        matches = [c for c in checks['check_runs'] if c['id']==j['id']]
        assert len(matches)==1
        c = matches[0]
        assert c['name']==j['name'] and c['head_sha']==HEAD and c['conclusion']==j['conclusion']
        assert f'/actions/runs/{runid}/job/{j["id"]}' in c['details_url']
    archives = {}
    inventory = []
    for a in artifacts['artifacts']:
        assert a['workflow_run']['id']==runid and a['workflow_run']['head_sha']==HEAD
        body=hold(folder/(str(a['id'])+'.zip'))
        assert len(body)==a['size_in_bytes'] and 'sha256:'+sha(body)==a['digest']
        r=next(r for r in retained['archives'] if r['artifact_id']==a['id'])
        assert r['bytes']==len(body) and r['sha256']==sha(body)
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            infos=z.infolist(); names=[i.filename for i in infos]
            assert len(names)==len(set(names))
            assert all(not n.startswith('/') and '..' not in PurePosixPath(n).parts and '\\' not in n for n in names)
            assert all(not i.flag_bits & 1 and not stat.S_ISLNK(i.external_attr>>16) for i in infos)
            payload={n:z.read(n) for n in names}  # CRC checked by zipfile, no extraction.
        assert len(payload)==r['members'] and sum(map(len,payload.values()))==r['expanded_bytes']
        archives[a['id']]=payload
        inventory.append(dict(artifact_id=a['id'],name=a['name'],bytes=len(body),sha256=sha(body),members=len(payload),expanded_bytes=sum(map(len,payload.values()))))
    return metadata,archives,inventory

main, archives, inventory=load_scope(ROOT/'.runtime/ci-799b-original-archives',RUN,9)
integration, intarchives, intinventory=load_scope(ROOT/'.runtime/ci-799b-integration-original-archives',INT,1)
intpayload=next(iter(intarchives.values()))
assert set(intpayload)=={'qualification-bootstrap.json','merge-qualification.json'}
bootstrap=json.loads(intpayload['qualification-bootstrap.json'])
qualification=json.loads(intpayload['merge-qualification.json'])
assert bootstrap['expected_sha']==HEAD and bootstrap['selected_run']['id']==RUN
assert bootstrap['original_qualifier_returncode']==0
assert bootstrap['original_qualification']==dict(bytes=len(intpayload['merge-qualification.json']),sha256=sha(intpayload['merge-qualification.json']))
assert bootstrap['merge_performed'] is False and qualification['merge_performed'] is False
assert qualification['expected_sha']==HEAD and qualification['verification_run_id']==RUN
q=qualification['qualification']
assert q['status']=='exact_selected_software_integration_verified'
assert q['head_sha']==HEAD and q['verification_run_id']==RUN and q['verification_attempt']==1
assert set(q['jobs'])=={j['name'] for j in main['JOBS']['jobs'] if j['conclusion']=='success'}
assert set(q['excluded_jobs_not_qualified'])=={j['name'] for j in main['JOBS']['jobs'] if j['conclusion']=='skipped'}

current_sources={p.relative_to(ROOT).as_posix():sha(hold(p)) for p in sorted((ROOT/'src/djai').glob('*.py'))}
current_tests={p.relative_to(ROOT).as_posix():sha(hold(p)) for p in sorted((ROOT/'tests').glob('*.py')) if p.name.startswith('test_')}
assert len(current_sources)==116 and len(current_tests)==126
LIMITS=dict(process_tree_mib=3072,available_floor_mib=256,deadline_seconds=600,minimum_launch_mib=1536)
INPUTS=dict(check_staged=False,check_container=False,check_candidates=True,check_native=True,check_public_path=True,check_torch=True,check_effects=True)
summaries=[]

def xml_info(body):
    e=ET.fromstring(body);cases=list(e.iter('testcase'))
    counts=dict(collected=len(cases),passed=0,failures=0,errors=0,skips=0)
    skipped=[]
    for c in cases:
        f=c.find('failure');er=c.find('error');s=c.find('skipped')
        if f is not None:counts['failures']+=1
        elif er is not None:counts['errors']+=1
        elif s is not None:
            counts['skips']+=1;skipped.append(dict(classname=c.get('classname'),name=c.get('name'),reason=s.get('message')))
        else:counts['passed']+=1
    return counts,skipped,[c.get('classname','')+'::'+c.get('name','') for c in cases]

def selected_guard(payload, row):
    b=payload[row['path']];assert sha(b)==row['sha256']
    g=json.loads(b)
    assert g['status']=='complete' and g['returncode']==0 and g['source_inventory_unchanged'] is True
    assert g['command']==row['command'] and g['limits']==LIMITS
    prefix=row['path'].rsplit('/',1)[0]
    for stream in ['stdout','stderr']:assert sha(payload[prefix+'/'+stream+'.txt'])==g[stream+'_sha256']
    sources={k.replace('\\','/').split('/src/djai/')[1]:v for k,v in g['source_hashes_at_launch'].items()}
    assert sources=={k.split('/src/djai/')[-1] if '/src/djai/' in k else k.removeprefix('src/djai/'):v for k,v in current_sources.items()}
    assert 0 <= g['elapsed_seconds'] <= 600 and g['peak_process_tree_rss_mib'] <=3072
    return dict(path=row['path'],sha256=sha(b),command=g['command'],elapsed_seconds=g['elapsed_seconds'],production_source_count=len(sources))

for jobname, j in q['jobs'].items():
    payload=archives[j['artifact_id']]
    artifact=next(a for a in main['ARTIFACTS']['artifacts'] if a['id']==j['artifact_id'])
    assert j['artifact_digest']==artifact['digest']
    inputsbody=payload[next(n for n in payload if n.endswith('selected-inputs.json'))]
    assert sha(inputsbody)==j['inputs_sha256']
    inputs=json.loads(inputsbody)
    assert inputs['head_sha']==HEAD and inputs['run_id']==RUN and inputs['run_attempt']==1 and inputs['inputs']==INPUTS
    xmls={sha(b):(n,*xml_info(b)) for n,b in payload.items() if n.endswith('.xml')}
    row=dict(job=jobname,artifact_id=j['artifact_id'],xml=[],guards=[])
    for n,b in payload.items():
        if n.endswith('.xml'):
            counts,skips,ids=xml_info(b)
            row['xml'].append(dict(path=n,sha256=sha(b),counts=counts,excluded_skips=skips,case_ids=ids if len(ids)<=53 else None))
            if 'receipt-portability-original' in n:assert counts==dict(collected=4,passed=1,failures=3,errors=0,skips=0)
            else:assert counts['failures']==counts['errors']==0
    def check_claims(v):
        if isinstance(v,dict):
            if 'xml_sha256' in v:
                n,c,s,ids=xmls[v['xml_sha256']]
                assert v['collected']==c['collected'] and v['passed']==c['passed'] and len(v['excluded_skips'])==c['skips']
                assert [x['reason'] for x in v['excluded_skips']]==[x['reason'] for x in s]
            if 'case_ids' in v and 'tests' in v:
                assert v['case_ids']==xmls[v['tests']['xml_sha256']][3]
            if set(['path','sha256']).issubset(v) and v['path'] in payload:
                assert sha(payload[v['path']])==v['sha256']
                if 'command' in v and '/guarded-' in v['path']:row['guards'].append(selected_guard(payload,v))
            for x in v.values():check_claims(x)
        elif isinstance(v,list):
            for x in v:check_claims(x)
    check_claims(j)
    if jobname.startswith('Base software'):
        assert j['pyin_production']['subject_mode']=='DJAI_PYIN_CANONICAL=1'
        for key,count in [('pyin_production',28),('automatic_discovery',10)]:
            assert j[key]['tests']['passed']==j[key]['tests']['collected']==count and not j[key]['tests']['excluded_skips']
        epochbody=payload['.runtime/discovery-current-ci/CURRENT-EPOCH.json'];epoch=json.loads(epochbody)
        assert sha(epochbody)==j['automatic_discovery']['epoch_sha256']
        assert epoch['row_count']==len(epoch['rows'])==242
        assert {r['path']:r['sha256'] for r in epoch['rows']}==current_sources|current_tests
        native=json.loads(payload[j['native']['path']])
        assert native['status']=='complete' and native['frozen_inputs_unchanged'] is True
        assert [x['case'] for x in native['cases']]==j['native']['cases'] and all(c['status']=='complete' for c in native['cases'])
        assert all(c['cleanup_complete'] and c['supervisor_thread_stopped'] and all(p['same_identity_alive'] is False for p in c['remembered_owned_processes']) for c in native['final_cleanup'])
        row['native_cases']=j['native']['cases'];row['epoch_rows']=242
        if 'public' in j:
            pub=json.loads(payload[j['public']['path']]);assert pub['status']=='complete' and pub['frozen_inputs_unchanged'] is True
            assert pub['cleanup']['cleanup_complete'] and not pub['cleanup']['errors']
            assert [c['case'] for c in pub['cases']]==['2-source','3-source','20-source']
            row['public_cases']=[]
            for c,n in zip(pub['cases'],[2,3,20]):
                assert c['status']==c['validation_status']=='complete' and c['returncode']==0
                assert c['planned_source_count']==c['prepared_source_count']==n and c['actual_frames']==c['requested_frames']
                assert c['public_execution']['cleanup_complete'] and len(c['public_execution']['automatic_analysis'])==n
                row['public_cases'].append({k:c[k] for k in ['case','requested_frames','actual_frames','planned_source_count','prepared_source_count','returncode','validation_status']})
    if 'adjacent' in j:
        a=j['adjacent']; scope=a['scope']
        for suffix,key in [('admission.json','admission_sha256'),('terminal.json','terminal_sha256')]:
            assert sha(payload[f'verification/adjacent-{scope}-{suffix}'])==a[key]
        terminal=json.loads(payload[f'verification/adjacent-{scope}-terminal.json'])
        assert terminal['passed']==a['tests']['passed'] and terminal['failures']==terminal['errors']==terminal['skips']==0
        assert terminal['source_epoch']=='current116_source126_tests'
        guards=[(n,b) for n,b in payload.items() if n.endswith('/result.json') and sha(b)==a['guard_sha256']]
        assert len(guards)==1
        n,b=guards[0];g=json.loads(b)
        row['guards'].append(selected_guard(payload,dict(path=n,sha256=sha(b),command=g['command'])))
        assert terminal['command']==g['command']
    summaries.append(row)

workflow=hold(ROOT/'.github/workflows/verify.yml').decode()
assert "DJAI_PYIN_CANONICAL: '1'" in workflow
assert 'run: python -B development/discovery-current-ci-candidate/prepare_epoch.py --run' in workflow
assert '--junitxml=verification/discovery-ci-software-tests.xml' in workflow
for j in main['JOBS']['jobs']:
    if j['name'].startswith('Base software'):
        steps={s['name']:s['conclusion'] for s in j['steps']}
        assert steps['Verify exact pYIN production connection']==steps['Verify exact automatic discovery retention']=='success'
for path,pin in bootstrap['retained_code'].items():
    body=hold(ROOT/path);assert pin==dict(bytes=len(body),sha256=sha(body))

# Terminal local byte/owner rehold: never upgrade retained native paths to live paths.
for path,(owner,digest) in list(LEDGER.items()):
    p=Path(path);s=p.lstat()
    assert owner==(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)
    assert sha(p.read_bytes())==digest
report=dict(schema='ci799b-original-archives-independent-review-v1',status='verified_retained_actual_selected_software_scope',head=HEAD,verification_run_id=RUN,integration_run_id=INT,
            archives=inventory,integration_archives=intinventory,jobs=summaries,metadata=[reference(ROOT/folder/(name+'.json')) for folder in ['.runtime/ci-799b-original-archives','.runtime/ci-799b-integration-original-archives'] for name in ['RUN','JOBS','CHECKS','ARTIFACTS','RETAINED']],
            selected_inputs=INPUTS,original_qualification=dict(bytes=len(intpayload['merge-qualification.json']),sha256=sha(intpayload['merge-qualification.json'])),
            source_authority=dict(production_count=116,permanent_test_count=126,canonical_automatic_analysis_sha256=current_sources['src/djai/automatic_analysis.py']),
            mandatory_flag_authority='Retained exact-head workflow declares DJAI_PYIN_CANONICAL=1; exact successful job steps and all 28 literal canonical cases corroborate it. Guard receipts do not serialize an environment map.',
            exclusions=q['claims_excluded']+q['excluded_jobs_not_qualified']+['The retained intentional red receipt has three failures and one pass; reproduction only.','Historical adjacent guards are retained but are not counted as fresh CI cases.','No natural JamALT result, listening quality, broad product acceptance, branch policy approval, merge or live cloud file continuity is asserted.'],
            actions=dict(project_imports=False,tests_run=False,cloud_actions=False,archive_extraction=False,merge=False),review_script=reference(Path(__file__)))
dest=OUT/'REVIEW.json'
with dest.open('x',encoding='utf-8',newline='\n') as f:f.write(json.dumps(report,indent=2)+'\n')
print(json.dumps(reference(dest)))
