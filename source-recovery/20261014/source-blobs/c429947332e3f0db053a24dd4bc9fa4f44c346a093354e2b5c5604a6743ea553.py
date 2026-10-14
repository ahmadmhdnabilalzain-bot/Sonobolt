"""One-use literal archive of two closed successor gates."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd(); reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=reg.read_bytes(); data=json.loads(before); prior=deepcopy(data['files']); assert len(prior)==1260
specs=[('generated-intro-variable-successor','9e8713b7513a43bbbf62f1781e13dfd1',7,2,237,'Five pass. Two real variable-deck pitch assertions fail unchanged limits. Beat assertions on those cases remain unreached. Higher-quality backend successor pending.'),('intro-rhythm-clock-green','d1956139fb4f41e8bad9cf8e95c46a51',13,0,307,'All controlled producer/terminal clock controls pass. Neural boundary controlled. No real installed-model inference or bar/phrase/no-intro qualification demonstrated.')]
for label,gid,total,failures,members,scope in specs:
    raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in ('result.json','stdout.txt','stderr.txt','tests.xml')}
    guard=json.loads(raw['result.json']); assert guard['output_directory'].endswith('guarded-'+gid)
    cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'))
    assert len(cases)==total and sum(c.find('failure') is not None for c in cases)==failures
    assert not any(c.find(t) is not None for c in cases for t in ('error','skipped'))
    assert guard['returncode']==(1 if failures else 0)
    assert guard['status']==('failed' if failures else 'complete')
    if not failures:
        for n in ('stdout.txt','stderr.txt'): assert hashlib.sha256(raw[n]).hexdigest()==guard[n.replace('.txt','_sha256')]
        assert guard['source_inventory_unchanged']
    else:
        assert 'source_inventory_unchanged' not in guard and 'stdout_sha256' not in guard
    manifest={'schema':'closed-intro-successor-gate-v1','guard_id':gid,'scope':scope,'counts':{'tests':total,'passed':total-failures,'failures':failures,'errors':0,'skipped':0},'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':not failures,'packet_preflight_postflight':{'members':members,'errors':0},'files':{}}
    folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
    for n,value in raw.items():
        path=folder/f'{label}-{n}';path.write_bytes(value)
        row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
        data['files'].append(row);manifest['files'][path.name]=row
    value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json';path.write_bytes(value)
    data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1260]==prior and len(data['files'])==1270 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1260,'after':1270,'preserved_prior_rows':True,'literal_raw_files':8,'derived_manifests':2}))
