"""One-use closed connected10 literal archive with controlled musical scope."""
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before);prior=data['files'][:]
assert len(prior)==1320
label='generated-intro-connected-json';raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in ('result.json','stdout.txt','stderr.txt','tests.xml')}
guard=json.loads(raw['result.json']);cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'))
assert guard['output_directory'].endswith('guarded-0c60756837dc4c56ba119b93ed023107')
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged']
assert len(cases)==10 and not any(c.find(t) is not None for c in cases for t in ('failure','error','skipped'))
for n in ('stdout.txt','stderr.txt'):assert hashlib.sha256(raw[n]).hexdigest()==guard[n.replace('.txt','_sha256')]
test=root/'development/generated-intro-connected-tests/test_connected_intro.py';value=test.read_bytes()
assert len(value)==21720 and hashlib.sha256(value).hexdigest()=='d8e8a288c560a6929702d03ad2ee72f83e26d1294189f9316b1247e89c24ed05'
folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
manifest={'schema':'closed-connected-intro-json-green-v1','guard_id':'0c60756837dc4c56ba119b93ed023107','scope':'Ten unchanged actual controlled cases pass:4/4 and3/4 eight-bar intro/full40s output, shared6component PCM excluding provided vocal stem, independent entire EQ/bass/fullfade PCM, pitch/pulse placement, distant-pair/no-provider/insufficient-target refusal, late excluded-vocal/output mutation retraction. Qualified test-only discovery/stems. No real learned bars, leakage acceptance, public automatic selector integration or artistic acceptance.','guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':True,'packet_preflight_postflight':{'members':156,'errors':0},'counts':{'passed':10,'failed':0,'errors':0,'skipped':0},'files':{}}
for n,value in raw.items():
 path=folder/f'{label}-{n}'
 with path.open('xb') as stream:stream.write(value)
 assert path.read_bytes()==value
 row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
 data['files'].append(row);manifest['files'][path.name]=row
value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
with path.open('xb') as stream:stream.write(value)
data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1320]==prior and len(data['files'])==1325 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1320,'after':1325,'literal_raw_files':4,'derived_manifests':1,'preserved_prior_rows':True}))
