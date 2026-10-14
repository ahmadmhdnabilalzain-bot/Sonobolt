"""One-use archive of actual failed R3 warning gate, with scoped postflight."""
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before)
assert len(data['files'])==1270;prior=data['files'][:]
label='generated-intro-variable-r3';names=('result.json','stdout.txt','stderr.txt','tests.xml')
raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in names}
guard=json.loads(raw['result.json']);assert guard['output_directory'].endswith('guarded-6f04f7ec83c7497aa26cefecec7a438d')
assert guard['status']=='failed' and guard['returncode']==1 and 'source_inventory_unchanged' not in guard
cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'));assert len(cases)==7 and sum(c.find('failure') is not None for c in cases)==4
assert not any(c.find(tag) is not None for c in cases for tag in ('error','skipped'))
folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
manifest={'schema':'actual-r3-warning-gate-v1','guard_id':'6f04f7ec83c7497aa26cefecec7a438d','counts':{'tests':7,'failures':4,'passed':3,'errors':0,'skipped':0},'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'packet_preflight_postflight':{'members':332,'errors':0},'successful_terminal_source_assertion':False,'scope':'Four positive cases stop at real NaN-ratio reset warning before pitch/beat/linearity acceptance. Original CLI explicit zero origin causes initial0/0; implicit-origin adapter successor pending. Three changed-authority refusal controls pass. No diagnostic tolerance relaxation.','files':{}}
for n,value in raw.items():
    path=folder/f'{label}-{n}'
    with path.open('xb') as stream:stream.write(value)
    row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
    data['files'].append(row);manifest['files'][path.name]=row
value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
with path.open('xb') as stream:stream.write(value)
data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1270]==prior and len(data['files'])==1275 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1270,'after':1275,'literal_raw_files':4,'derived_manifests':1,'preserved_prior_rows':True}))
