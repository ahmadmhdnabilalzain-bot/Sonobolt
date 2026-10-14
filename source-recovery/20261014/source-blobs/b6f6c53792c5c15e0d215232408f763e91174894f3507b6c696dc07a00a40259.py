"""One-use post-integration gates and literal host source captures."""
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as E
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before);prior=data['files'][:]
assert len(prior)==1359
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
cloud=(root/'.runtime/cloud-reports/hdemucs-admission-integrated-cloud-pins.json').read_bytes();local=(root/'.runtime/HDEMUCS-ADMISSION-INTEGRATED-PINS.json').read_bytes()
assert ident(cloud)=={'bytes':204482,'sha256':'66c0f52bdc9ce3977e4f3e77c886a5af973b8c7a7047974e46a4a0e87dcce35a'}
assert ident(local)=={'bytes':291010,'sha256':'5794857d85c19f57ef0c602822120b7237b5cdda4e38d1451d947c9b2d3cde7a'}
pins=json.loads(cloud);assert pins['files']==json.loads(local)['files'] and len(pins['files'])==243
sources={'/workspaces/djai-engine/'+n:r['sha256'] for n,r in pins['files'].items() if n.startswith('src/djai/')}
assert len(sources)==114
raw={'cloud-source-pins.json':cloud,'local-source-pins.json':local,
     'local-integration-result.json':(root/'.runtime/HDEMUCS-ADMISSION-INTEGRATION/RESULT.json').read_bytes()}
# Root already read the actual cloud integration result directly from the helper.
scopes=[]
for label,gid,expected in [('focused','be718426fae54e8c9721e2f95d482db6',(48,0)),('full','4d68fee943e64f1ebff69f2b318142af',(1616,5)),('effects','b39ec5ec16d04eba8c63fdb5c8b3eb7a',(27,0))]:
 current={n:(root/'.runtime/cloud-reports'/f'hdemucs-admission-integrated-{label}-{n}').read_bytes() for n in ('result.json','stdout.txt','stderr.txt','tests.xml')}
 guard=json.loads(current['result.json']);assert guard['output_directory'].endswith('guarded-'+gid)
 assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] and guard['source_hashes_at_launch']==sources
 for n in ('stdout.txt','stderr.txt'):assert ident(current[n])['sha256']==guard[n.replace('.txt','_sha256')]
 cases=list(E.fromstring(current['tests.xml']).iter('testcase'));skipped=[c for c in cases if c.find('skipped') is not None]
 assert len(cases)==expected[0] and len(skipped)==expected[1] and not any(c.find('failure') is not None or c.find('error') is not None for c in cases)
 if label in ('focused','full'):assert len([c for c in cases if c.attrib['classname'].endswith('test_hdemucs_admission')])==10
 if label=='effects':assert all(any(c.attrib['name']==name for c in cases) for name in ('test_real_ffmpeg_echo_retains_measured_tail_and_source_identity','test_real_ffmpeg_cut_ramp_executes_declared_stereo_exchange','test_real_ffmpeg_scratch_is_ducked_and_bound_to_prepared_source_controls'))
 scopes.append({'label':label,'guard_id':gid,'collected':len(cases),'passed':len(cases)-len(skipped),'skipped':[{'name':c.attrib['name'],'reason':c.find('skipped').attrib['message']} for c in skipped],'failures':0,'errors':0,'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'source_preflight_postflight_members':243,'source_preflight_postflight_errors':0})
 raw.update({label+'-'+n:b for n,b in current.items()})
label='hdemucs-admission-integrated-gates';folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
manifest={'schema':'closed-integrated-hdemucs-admission-gates-v1','scope':'Exact declaration minimum_startup_seconds=10 and permanent ten regressions integrated on both hosts. Actual focused48, full1616 software and separately selected27 real-effect checks. Full five skips retain two unavailable model fixtures plus three initially unselected effects, which passed only in the separate effects execution. No public20 pass, guaranteed model startup duration, natural vocal-removal quality or expert DJ acceptance.','gates':scopes,'files':{}}
for n,b in raw.items():
 p=folder/n
 with p.open('xb') as f:f.write(b)
 assert p.read_bytes()==b
 row={'tracked_path':p.relative_to(root).as_posix(),**ident(b),'original_local_path':str(root/'.runtime') if n.endswith('pins.json') else str(root/'.runtime/cloud-reports')}
 data['files'].append(row);manifest['files'][n]=row
b=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();p=folder/'MANIFEST.json'
with p.open('xb') as f:f.write(b)
assert p.read_bytes()==b
data['files'].append({'tracked_path':p.relative_to(root).as_posix(),**ident(b),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1359]==prior and len(data['files'])==1375 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1359,'after':1375,'literal_raw_files':15,'derived_manifests':1,'preserved_prior_rows':True}))
