"""One-use preservation of actual audio GREEN and pre-inference setup failure."""
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before)
assert len(data['files'])==1275;prior=data['files'][:]
specs=[('generated-intro-variable-r3-origin','150187e59a1c43b190126bff3eeefdc0',('result.json','stdout.txt','stderr.txt','tests.xml'),True,352,'Seven actual standalone variable audio controls pass: unchanged pitch, independent beat placement, exact frames, high-amplitude common gain and generated-source association. Not six-channel/customer, automatic musical qualification, or resolution of historical FFmpeg constant-deck pitch failures.'),('installed-beat-observation-initial','17acca6ccc944366875d6111dfee439a',('result.json','stdout.txt','stderr.txt'),False,125,'Setup fails before project/model imports: original pytest235 fixture path was rotated away. No actual baseline/model inference. Fresh durable pytest238 inputs are separately retained with new literal hashes; old source epoch remains unchanged.')]
for label,gid,names,success,members,scope in specs:
    raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in names};guard=json.loads(raw['result.json'])
    assert guard['output_directory'].endswith('guarded-'+gid)
    assert guard['status']==('complete' if success else 'failed') and guard['returncode']==(0 if success else 1)
    if success:
        cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'));assert len(cases)==7
        assert not any(c.find(t) is not None for c in cases for t in ('failure','error','skipped'))
        assert guard['source_inventory_unchanged']
        for n in ('stdout.txt','stderr.txt'):assert hashlib.sha256(raw[n]).hexdigest()==guard[n.replace('.txt','_sha256')]
    else:assert 'source_inventory_unchanged' not in guard and not raw['stdout.txt']
    folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
    manifest={'schema':'actual-variable-model-setup-receipts-v1','guard_id':gid,'scope':scope,'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':success,'packet_preflight_postflight':{'members':members,'errors':0},'files':{}}
    for n,value in raw.items():
        path=folder/f'{label}-{n}'
        with path.open('xb') as stream:stream.write(value)
        row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
        data['files'].append(row);manifest['files'][path.name]=row
    value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
    with path.open('xb') as stream:stream.write(value)
    data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1275]==prior and len(data['files'])==1284 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1275,'after':1284,'literal_raw_files':7,'derived_manifests':2,'preserved_prior_rows':True}))
