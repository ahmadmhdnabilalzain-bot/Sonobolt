"""Metadata-only outcome audit; never import the subject or execute tests."""
from pathlib import Path
import hashlib
import json
import os
import stat
import xml.etree.ElementTree as ET

ROOT = Path.cwd()
HERE = ROOT/'.runtime/discovery-retention262-actual'
FAMILY = ROOT/'development/automatic-discovery-proof-reuse-retention-successor'
CLOUD = '/workspaces/djai-engine/'
GUARD = CLOUD+'.runtime/verification/guarded-296e46d8c70e41368ddc87145330e2eb'
held = {}
def identity(path):
    s=path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not path.is_symlink()
    parents=[]
    for p in path.parents:
        q=p.lstat(); assert stat.S_ISDIR(q.st_mode) and not p.is_symlink()
        parents.append((str(p),q.st_dev,q.st_ino,q.st_mode))
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))
def hold(path):
    path=path.absolute(); before=identity(path)
    with path.open('rb') as stream:
        s=os.fstat(stream.fileno())
        assert (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)==before[:6]
        raw=stream.read()
        s=os.fstat(stream.fileno())
        assert (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)==before[:6]
    assert identity(path)==before
    if path in held: assert held[path]==(before,raw)
    held[path]=(before,raw)
    return raw
def ref(path):
    raw=hold(path)
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def pinned(path,size,digest):
    raw=hold(path)
    assert len(raw)==size and hashlib.sha256(raw).hexdigest()==digest
    return json.loads(raw)
freeze=pinned(FAMILY/'SOURCE-FREEZE.json',52421,'10312bd4ae8818616d6b448d8b5a0716f13c16a63991671bdd1526112a517587')
manifest=pinned(FAMILY/'CONTROL-MANIFEST.json',4567,'00a337d26814c1b99ce2b1595ab528bd03b15192980ed12dd1c246f9e7ee936f')
rows=freeze['owned_files']+freeze['external_files']; assert len(rows)==262 and len({r['path'] for r in rows})==262
for r in rows:
    raw=hold(ROOT/r['path'])
    assert len(raw)==r['bytes'] and hashlib.sha256(raw).hexdigest()==r['sha256'],r['path']
sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
assert sources==freeze['production_source_members'] and len(sources)==116
assert tests==freeze['permanent_test_members'] and len(tests)==126
raw_refs={name:ref(HERE/name) for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
guard=json.loads(held[HERE/'result.json'][1])
assert guard['status']=='complete' and guard['returncode']==0 and guard['output_directory']==GUARD
assert guard['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert guard['command']==manifest['command'][manifest['command'].index('--')+1:]
assert guard['source_inventory_unchanged'] is True
assert guard['stdout_sha256']==raw_refs['stdout.txt']['sha256'] and guard['stderr_sha256']==raw_refs['stderr.txt']['sha256']
expected_launch={CLOUD+r['path']:r['sha256'] for r in rows if r['path'] in sources}
assert guard['source_hashes_at_launch']==expected_launch and len(expected_launch)==116
assert 0<=guard['elapsed_seconds']<=600 and 0<=guard['peak_process_tree_rss_mib']<=3072
assert guard['minimum_sampled_available_memory_mib']>=256
xml=ET.fromstring(held[HERE/'tests.xml'][1]); suites=list(xml.iter('testsuite')); cases=list(xml.iter('testcase'))
actual=[{'classname':c.attrib['classname'],'name':c.attrib['name']} for c in cases]
assert actual==manifest['expected_cases'] and len(cases)==len({(c['classname'],c['name']) for c in actual})==10
counts={'passed':0,'failed':0,'errors':0,'skipped':0}
for c in cases:
    tags=[n.tag for n in c]
    assert all(t not in tags for t in ('failure','error','skipped'))
    counts['passed']+=1
assert len(suites)==1 and {k:int(suites[0].attrib[k]) for k in ('tests','failures','errors','skipped')}=={'tests':10,'failures':0,'errors':0,'skipped':0}
stdout=held[HERE/'stdout.txt'][1].decode('utf-8')
junit=next(v.split('=',1)[1] for v in guard['command'] if v.startswith('--junitxml='))
assert junit in stdout and '10 passed in 1.60s' in stdout
source_peer=ref(ROOT/'.runtime/automatic-discovery-proof-reuse-independent/RETENTION262-SOURCE-REVIEW.json')
assert source_peer['bytes']==4059 and source_peer['sha256']=='7172563da45af6e228addd1b3b56b83c15f5b2fd2809fad9374aeba6778224a1'
operator_peer=ref(ROOT/'.runtime/natural-analysis-queue-independent/DISCOVERY262-OPERATOR-SOURCE-REVIEW.json')
assert operator_peer['bytes']==2538 and operator_peer['sha256']=='9df557c9ae3f7293af10c7d2b7eb2b5b7ae02f19535fd2d294acd479d7d6b6d3'
original_refs={name:{**r,'path':junit if name=='tests.xml' else GUARD+'/'+name} for name,r in raw_refs.items()}
q={'schema':'automatic-discovery-proof-reuse-retention-ten-controls-qualified-v1',
 'status':'qualified_actual_private_ten_software_controls_only','scope':'actual Linux private software controls with controlled small files, registry metadata, computation and clocks',
 'subject_and_test_author_is_qualifier':True,
 'independence_scope':'Literal execution-metadata audit; source/method peer and operator peer were separate agents. This is not an independent reauthoring of test methodology.',
 'outcome':{'counts':counts,'total':10,'exact_cases':actual,'junit_class_and_names_exact':True,'junit_seconds':suites[0].attrib['time'],'pytest_reported_seconds':'1.60'},
 'guard':{'status':guard['status'],'returncode':guard['returncode'],'output_directory':GUARD,'command':guard['command'],'limits':guard['limits'],
 'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],
 'minimum_sampled_available_memory_mib':guard['minimum_sampled_available_memory_mib'],'source_inventory_unchanged':True,'recorded_stdout_stderr_hashes_match_retained':True},
 'original_cloud_records':original_refs,'local_retained_records':raw_refs,'source_epoch_reference':ref(FAMILY/'SOURCE-FREEZE.json'),
 'command_manifest_reference':ref(FAMILY/'CONTROL-MANIFEST.json'),'subject_reference':manifest['subject_reference'],'test_reference':manifest['test_reference'],
 'independent_source_review_reference':source_peer,'independent_operator_review_reference':operator_peer,
 'source_audit':{'local_current_frozen_rows_checked':262,'local_current_row_mismatches':[],'local_production_members':116,'local_permanent_test_members':126,
 'guard_original_launch_sources_exact':116,'guard_original_postinventory_unchanged':True,
 'whole_private_epoch_during_execution_basis':'All ten genuine subject fixture setup/teardown checks passed under the pinned test body; each checks complete262 hashes/physical holds and canonical membership.',
 'fresh_cloud_postflight_by_qualifier':False,'copied_records_transport':'Root supplied original cloud records at the named local paths; qualifier made no cloud request or claim of local continuity with cloud inodes.'},
 'earned_boundaries':['D1 exact selected JSON and one fewer initial retained asset read; final full read remains',
 'D2-D5 same-byte inode, changed bytes, resource callback and original source mutation refusals',
 'D6 forged proof/custom subclass path performs original read; D7 original custom clock/grant parity',
 'D8 controlled timing charges and exact510-second analysis boundary refusal with no worker launch',
 'D9 original postworker registry/final model proof and pre-clock returned-artifact owner remain; same-byte foreign final refusal preserves replacement',
 'D10 original fatal identity/cause and capture-context cleanup'],
 'limitations':['No real checkpoint inference or source audio processed by these controls.','Reported suite elapsed time is not a speedup benchmark.',
 'No natural pair completion, musical accuracy, output render, canonical activation or CI/merge acceptance.',
 'Original failed318 and unexecuted251 predecessor remain separate and unchanged.'],
 'activation':False,'performance_speedup_qualified':False,'natural_pair_complete':False,'musical_accuracy_qualified':False,'numerical_work_by_qualifier':False,
 'qualification_script_reference':ref(Path(__file__).absolute())}
for path,(stamp,raw) in list(held.items()): assert hold(path)==raw and held[path][0]==stamp
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))==sources
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==tests
raw=(json.dumps(q,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode('utf-8')
out=HERE/'QUALIFIED.json'
with out.open('xb') as stream:
    stream.write(raw);stream.flush();os.fsync(stream.fileno())
assert out.read_bytes()==raw
print(json.dumps({'path':out.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'counts':counts,'rows_checked':262}))
