"""One-use actual HDEMUCS timeout diagnosis and unchanged-production RED."""
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before);prior=data['files'][:]
assert len(prior)==1325
label='hdemucs-admission-red';raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in ('result.json','stdout.txt','stderr.txt','tests.xml')}
guard=json.loads(raw['result.json']);cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'))
assert guard['output_directory'].endswith('guarded-46c13b8c455e431997bb184a7fb93aad')
assert guard['status']=='failed' and guard['returncode']==1
assert len(cases)==10 and sum(c.find('failure') is not None for c in cases)==5
assert not any(c.find(t) is not None for c in cases for t in ('error','skipped'))
specs=[(label,raw,{'schema':'unchanged-stem-admission-red-v1','scope':'Current-production subject10-case RED:five floor/shortgrant failures,five original-budget/fitting/fatal-owned-cleanup controls pass. Numerical/registry/OS boundaries controlled. No fix or real model acceptance.','guard_id':'46c13b8c455e431997bb184a7fb93aad','guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':False,'packet_preflight_postflight':{'members':132,'errors':0}})]
label='public20-paired-stem-diagnosis';raw={n:(root/'.runtime/cloud-reports'/f'public20-paired-initial-{n}').read_bytes() for n in ('automatic-journal.json','leaf-request.json','leaf-status.json','leaf-worker.log')}
request=json.loads(raw['leaf-request.json']);status=json.loads(raw['leaf-status.json'])
assert status['status']=='failed' and status['cleanup_complete']
assert status['limits']['timeout_seconds']<4 and request['segment_seconds']==2
specs.append((label,raw,{'schema':'actual-public20-stem-timeout-diagnosis-v1','scope':'Literal journals bind actual newly installed HDEMUCS admission under old1s floor with3.5302317876s fair grant; owned worker timed out after3.76026225s and cleanup verified. Generic earlier failure is now causally attributed. No source fix/model quality/public mix success.','original_guard_id':'91b4cf3a3ba64cb093d4836fb357db41','remote_full_hashes_independently_verified':True}))
for label,raw,manifest in specs:
 folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;assert not folder.exists()
for label,raw,manifest in specs:
 folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False);manifest['files']={}
 for n,value in raw.items():
  path=folder/f'{label}-{n}'
  with path.open('xb') as stream:stream.write(value)
  assert path.read_bytes()==value
  original=(f'public20-paired-initial-{n}' if label=='public20-paired-stem-diagnosis' else f'{label}-{n}')
  row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/original)}
  data['files'].append(row);manifest['files'][path.name]=row
 value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
 with path.open('xb') as stream:stream.write(value)
 data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1325]==prior and len(data['files'])==1335 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1325,'after':1335,'literal_raw_files':8,'derived_manifests':2,'preserved_prior_rows':True}))
