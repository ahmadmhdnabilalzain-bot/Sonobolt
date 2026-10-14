"""One-use literal closed model-observation and production36 archive."""
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before)
assert len(data['files'])==1284;prior=data['files'][:]
specs=[('installed-beat-observation-durable','e3ca1a6ac65b4ecaaed38dd481b3bd05',('result.json','stdout.txt','stderr.txt','summary.json','report0.json','report1.json','observations0.json','observations1.json'),135,'Actual installed BeatThis route on two fresh synthetic carriers. Both results unavailable_rhythm/zero usable model pulses; unsupported eligibility. Ten inference-time native mappings explicitly not pre-admitted. No music accuracy, exhaustive ABI closure, customer intro or artistic acceptance.'),('paired-word-integrated','2056c48866e34399892dec542a2d1b84',('result.json','stdout.txt','stderr.txt','tests.xml'),242,'Exact earned three-module production integration plus permanent seven controls and two witnesses:36pass, including29 legacy. Full installed suite and fresh20-customer gate still pending; no transcription detector or artistic acceptance.')]
for label,gid,names,members,scope in specs:
    raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in names};guard=json.loads(raw['result.json'])
    assert guard['output_directory'].endswith('guarded-'+gid)
    assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged']
    for n in ('stdout.txt','stderr.txt'):assert hashlib.sha256(raw[n]).hexdigest()==guard[n.replace('.txt','_sha256')]
    if label=='installed-beat-observation-durable':
        summary=json.loads(raw['summary.json']);footer=json.loads(raw['stdout.txt'].splitlines()[-1])
        assert footer['terminal_observation_complete'] is True
        assert (len(raw['summary.json']),hashlib.sha256(raw['summary.json']).hexdigest())==(footer['summary_reference']['bytes'],footer['summary_reference']['sha256'])
        assert len(summary['sources'])==2 and len(summary['new_native_files_not_pre_admitted'])==10
        for i,item in enumerate(summary['sources']):
            assert item['status']=='unavailable_rhythm' and item['eligibility']=='unsupported_missing_qualification' and item['model_pulse_count']==0
            for prefix,field in [('report','full_model_report_reference'),('observations','artifact_reference')]:
                value=raw[prefix+str(i)+'.json'];expected=item[field]
                assert (len(value),hashlib.sha256(value).hexdigest())==(expected['bytes'],expected['sha256'])
    else:
        cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'));assert len(cases)==36
        assert not any(c.find(t) is not None for c in cases for t in ('failure','error','skipped'))
    folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
    manifest={'schema':'closed-model-production-receipts-v1','guard_id':gid,'scope':scope,'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':True,'packet_preflight_postflight':{'members':members,'errors':0},'files':{}}
    for n,value in raw.items():
        path=folder/f'{label}-{n}'
        with path.open('xb') as stream:stream.write(value)
        row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
        data['files'].append(row);manifest['files'][path.name]=row
    value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
    with path.open('xb') as stream:stream.write(value)
    data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1284]==prior and len(data['files'])==1298 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1284,'after':1298,'literal_raw_files':12,'derived_manifests':2,'preserved_prior_rows':True}))
