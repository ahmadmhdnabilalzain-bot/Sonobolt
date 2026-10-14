"""One-use archive of five actual closed gates, retaining prior registry rows."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd();regpath=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=regpath.read_bytes();registry=json.loads(before);prior=deepcopy(registry['files']);assert len(prior)==1235
base=root/'evidence/cloud/2026-10-09/post524b1de'
specs=[('paired-word-overlap-v2','c67b9e0ec42f40f59c50535aea1c9eba',36,0,311,'Complete controlled paired pipeline and regressions; no detector accuracy/artistic acceptance.'),
 ('generated-intro-primitive-green','efe1c85b21d146dfbcf81dc97d49d195',26,0,172,'Owned 3/4 and4/4 intro assembly/planned clock controls only. No variable audio, automatic bar/phrase eligibility or connected customer feature.'),
 ('generated-intro-variable-initial','1fac562dbf97452ebbafd9f0d8cd6a57',7,4,175,'Four positives stopped at diagnostic rejection before actual pitch/anchor/high-amplitude assertions; three changed-authority controls pass. Benign frame-summary parsing is a repair target.'),
 ('intro-rhythm-producer-initial','c4220ae89780409984a22e34ceaea8dd',11,3,254,'Eight controls pass; three positive routes reject legitimately changed owned-directory link count after publication. Learned boundary controlled; no real neural or eligibility acceptance.'),
 ('intro-rhythm-directory-clock-red','92069b10f1e34b438a74189652ca39aa',13,2,274,'Original11 pass after narrow directory repair; two reached final-clock tests fail DIDNOTRAISE. Clock repair and actual installed-model/customer activation remain pending.')]
for label,gid,total,failures,members,scope in specs:
    folder=base/label;assert not folder.exists()
    raw={name:(root/'.runtime/cloud-reports'/f'{label}-{name}').read_bytes() for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
    guard=json.loads(raw['result.json']);assert guard['output_directory'].endswith('guarded-'+gid)
    cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'))
    assert len(cases)==total and sum(c.find('failure') is not None for c in cases)==failures
    assert not any(c.find(tag) is not None for c in cases for tag in ('error','skipped'))
    if failures:
        assert guard['status']=='failed' and guard['returncode']==1 and 'source_inventory_unchanged' not in guard
    else:
        assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged']
        for name in ('stdout.txt','stderr.txt'):assert hashlib.sha256(raw[name]).hexdigest()==guard[name.replace('.txt','_sha256')]
    manifest={'schema':'closed-feature-gate-receipts-v1','guard_id':gid,'scope':scope,'counts':{'tests':total,'failures':failures,'passed':total-failures,'errors':0,'skipped':0},'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':not failures,'separate_packet_preflight_postflight':{'members':members,'errors':0},'files':{f'{label}-{name}':{'original_local_path':str(root/'.runtime/cloud-reports'/f'{label}-{name}'),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()} for name,value in raw.items()}}
    folder.mkdir(parents=True,exist_ok=False)
    for name,value in raw.items():
        path=folder/f'{label}-{name}'
        with path.open('xb') as stream:stream.write(value)
        registry['files'].append({'tracked_path':path.relative_to(root).as_posix(),**manifest['files'][path.name]})
    value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
    with path.open('xb') as stream:stream.write(value)
    registry['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert registry['files'][:1235]==prior and len(registry['files'])==1260 and regpath.read_bytes()==before
regpath.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':25,'before':1235,'after':1260,'prior_rows_unchanged':True}))
