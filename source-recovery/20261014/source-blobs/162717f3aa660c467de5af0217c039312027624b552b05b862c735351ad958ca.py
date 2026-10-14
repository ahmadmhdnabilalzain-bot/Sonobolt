"""One-use literal archives; failed gates retain their actual absent assertions."""
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=reg.read_bytes();data=json.loads(before);prior=data['files'][:]
assert len(prior)==1298
specs=[
 ('paired-word-integrated-full','497c43f6fcbb4a33be4d58f089030c58',242,1606,0,2,'Current paired production114 and installed full suite:1604 passes/two unavailable-fixture skips. Fresh public20 and musical acceptance remain separate.'),
 ('generated-intro-connected-initial','bf0ad6bb224a4547aa7feb22f6fb05ed',142,10,5,0,'Five passes/five failures. Three positive cases fail journal equality before waveform oracles; two late mutation cases fail equality before corruption hooks. No connected audio or terminal retraction success claimed.'),
 ('intro-customer-core-initial','997f894e42dc4609aa9c64583748f8b4',134,4,0,0,'Four genuine canonical customer-core controls pass with declared neural/pulse discovery seam. Automatic learned bars and installed detector accuracy remain unsupported.')]
prepared=[]
for label,gid,members,total,failures,skips,scope in specs:
 raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in ('result.json','stdout.txt','stderr.txt','tests.xml')}
 guard=json.loads(raw['result.json']);cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'))
 assert guard['output_directory'].endswith('guarded-'+gid)
 assert len(cases)==total and sum(c.find('failure') is not None for c in cases)==failures
 assert not any(c.find('error') is not None for c in cases)
 assert sum(c.find('skipped') is not None for c in cases)==skips
 assert guard['returncode']==(1 if failures else 0)
 assert guard['status']==('failed' if failures else 'complete')
 if not failures:
  assert guard['source_inventory_unchanged']
  for n in ('stdout.txt','stderr.txt'):assert hashlib.sha256(raw[n]).hexdigest()==guard[n.replace('.txt','_sha256')]
 folder=root/'evidence/cloud/2026-10-09/post524b1de'/label
 assert not folder.exists()
 prepared.append((label,gid,members,total,failures,skips,scope,raw,guard,folder))
for label,gid,members,total,failures,skips,scope,raw,guard,folder in prepared:
 folder.mkdir(exist_ok=False)
 manifest={'schema':'closed-integrated-connected-gates-v1','guard_id':gid,'scope':scope,'counts':{'total':total,'passed':total-failures-skips,'failed':failures,'skipped':skips,'errors':0},'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':not bool(failures),'packet_preflight_postflight':{'members':members,'errors':0},'files':{}}
 for n,value in raw.items():
  path=folder/f'{label}-{n}'
  with path.open('xb') as stream:stream.write(value)
  assert path.read_bytes()==value
  row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
  data['files'].append(row);manifest['files'][path.name]=row
 value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
 with path.open('xb') as stream:stream.write(value)
 data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1298]==prior and len(data['files'])==1313 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1298,'after':1313,'literal_raw_files':12,'derived_manifests':3,'preserved_prior_rows':True}))
