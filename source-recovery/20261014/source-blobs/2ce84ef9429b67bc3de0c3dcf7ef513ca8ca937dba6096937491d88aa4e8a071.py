"""One-use literal regression and fresh cloud runtime receipt preservation."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd(); regpath=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=regpath.read_bytes();registry=json.loads(before);prior=deepcopy(registry['files']);assert len(prior)==1223
base=root/'evidence/cloud/2026-10-09/post524b1de'
groups={
 'paired-word-regression-initial':['paired-word-overlap-regression-'+name for name in ('result.json','stdout.txt','stderr.txt','tests.xml')],
 'intro-runtime-setup':['intro-runtime-distribution-observation.json','intro-runtime-import-observation.json','intro-runtime-import-guard-result.json','beat-this-1.1.0-install-plan.json','rubberband-cli-observation.json','rubberband-cli-observation-help.stderr.txt']}
cases=list(ET.parse(root/'.runtime/cloud-reports/paired-word-overlap-regression-tests.xml').getroot().iter('testcase'))
assert len(cases)==29 and sum(c.find('failure') is not None for c in cases)==5 and not any(c.find(tag) is not None for c in cases for tag in ('error','skipped'))
guard=json.loads((root/'.runtime/cloud-reports/paired-word-overlap-regression-result.json').read_bytes());assert guard['status']=='failed' and guard['returncode']==1 and 'source_inventory_unchanged' not in guard
import_guard=json.loads((root/'.runtime/cloud-reports/intro-runtime-import-guard-result.json').read_bytes());assert import_guard['status']=='complete' and import_guard['returncode']==0 and import_guard['source_inventory_unchanged']
scopes={'paired-word-regression-initial':'29 actual private regression cases:24passed5failures0errors/skips. Five legacy auditing wrappers not entered because the candidate added a keyword. No backward compatibility or integration pass. Separate288source pre/postflight passes; failed guard has no terminal source assertion.',
 'intro-runtime-setup':'Fresh full installed distribution RECORD membership and active marker closure; all optional extension unresolved linkage rows retained. Actual guarded imports/native mapped files complete, no inference. RubberBand physical/version/help metadata and literal dry-run installation plan retained. Neither meter/phrase qualification nor audio backend behavior established.'}
for label,names in groups.items():
    folder=base/label;assert not folder.exists();raw={name:(root/'.runtime/cloud-reports'/name).read_bytes() for name in names}
    manifest={'schema':'literal-cloud-continuation-receipts-v1','scope':scopes[label],'files':{name:{'original_local_path':str(root/'.runtime/cloud-reports'/name),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()} for name,value in raw.items()}}
    folder.mkdir(parents=True,exist_ok=False)
    for name,value in raw.items():
        path=folder/name
        with path.open('xb') as stream:stream.write(value)
        registry['files'].append({'tracked_path':path.relative_to(root).as_posix(),**manifest['files'][name]})
    value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
    with path.open('xb') as stream:stream.write(value)
    registry['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert registry['files'][:1223]==prior and len(registry['files'])==1235 and regpath.read_bytes()==before
regpath.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':12,'before':1223,'after':1235,'prior_rows_unchanged':True}))
