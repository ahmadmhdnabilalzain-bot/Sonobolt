"""One-use archive of actual private gates; preserve every prior receipt row."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd(); regpath=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=regpath.read_bytes(); registry=json.loads(before); prior=deepcopy(registry['files']); assert len(prior)==1213
base=root/'evidence/cloud/2026-10-09/post524b1de'
for label,gid,counts,status,members in [
    ('paired-word-overlap-private-green','09e30a109686465a86bdf75854c82669',(7,0,0,0),'complete',276),
    ('generated-intro-initial','d68c4723c5e14bf39f963785cd3cb748',(30,27,0,0),'failed',137)]:
    folder=base/label; assert not folder.exists()
    raw={name:(root/'.runtime/cloud-reports'/f'{label}-{name}').read_bytes() for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
    guard=json.loads(raw['result.json']); assert guard['status']==status
    assert guard['output_directory'].endswith('guarded-'+gid)
    cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'))
    observed=(len(cases),sum(c.find('failure') is not None for c in cases),sum(c.find('error') is not None for c in cases),sum(c.find('skipped') is not None for c in cases))
    assert observed==counts and raw['stderr.txt']==b''
    if status=='complete':
        assert guard['returncode']==0 and guard['source_inventory_unchanged'] is True
        for name in ('stdout.txt','stderr.txt'): assert hashlib.sha256(raw[name]).hexdigest()==guard[name.replace('.txt','_sha256')]
    else:
        assert guard['returncode']==1 and 'source_inventory_unchanged' not in guard
        failures=[c.find('failure').attrib.get('message','') for c in cases if c.find('failure') is not None]
        assert sum('NotImplementedError' in msg for msg in failures)==25
    manifest={'schema':'actual-private-gate-receipts-v1','guard_id':gid,'counts':{'tests':counts[0],'failures':counts[1],'errors':counts[2],'skipped':counts[3],'passed':counts[0]-sum(counts[1:])},
        'guard_status':status,'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],
        'guard_final_source_assertion_present':status=='complete','separate_preflight_postflight':{'members':members,'errors':0},
        'scope':('Seven actual private paired-word cases; production not integrated, no detector accuracy/artistic qualification.' if status=='complete' else '25 unimplemented-feature failures plus two genuine existing constant-tempo pitch failures; three controls pass. No setup errors. No pitch tolerance changed. Failed guard has no terminal source assertion.'),
        'files':{f'{label}-{name}':{'original_local_path':str(root/'.runtime/cloud-reports'/f'{label}-{name}'),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()} for name,value in raw.items()}}
    folder.mkdir(parents=True,exist_ok=False)
    for name,value in raw.items():
        path=folder/f'{label}-{name}'
        with path.open('xb') as stream: stream.write(value)
        registry['files'].append({'tracked_path':path.relative_to(root).as_posix(),**manifest['files'][path.name]})
    value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode(); path=folder/'MANIFEST.json'
    with path.open('xb') as stream: stream.write(value)
    registry['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert registry['files'][:1213]==prior and len(registry['files'])==1223 and regpath.read_bytes()==before
regpath.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':10,'before':1213,'after':1223,'prior_rows_unchanged':True}))
