"""Read the completed selected Torch artifact; execute no project code."""
import hashlib
import importlib.util
import json
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('own_ci_metadata', HERE / 'verify_exact_ci.py')
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
run = v.api('actions/runs/37862526332')
v.require(run['head_sha'] == v.SHA and run['event'] == 'workflow_dispatch', 'Run association changed.')
artifacts = v.api('actions/runs/37862526332/artifacts?per_page=100')['artifacts']
rows = [a for a in artifacts if a['name'] == 'cpu-torch-verification']
v.require(len(rows) == 1, 'Torch artifact is missing or ambiguous.')
a = rows[0]
v.require(a['workflow_run']['id'] == 37862526332 and a['workflow_run']['head_sha'] == v.SHA,
          'Artifact run/commit differs.')
members = v.artifact_bytes(a)
xml = v.unique_member(members, 'torch-tests.xml')
cases = list(ET.fromstring(xml).iter('testcase'))
record = {'schema': 'selected-torch-actual-case-review-v1', 'run_id': 37862526332,
          'commit': v.SHA, 'artifact_id': a['id'], 'artifact_digest': a['digest'],
          'xml_sha256': hashlib.sha256(xml).hexdigest(), 'collected': len(cases),
          'cases': [{'name': c.attrib['name'], 'classname': c.attrib.get('classname'),
                     'status': ('failed' if c.find('failure') is not None else
                                'error' if c.find('error') is not None else
                                'skipped' if c.find('skipped') is not None else 'passed'),
                     'skip_reason': c.find('skipped').attrib.get('message')
                        if c.find('skipped') is not None else None} for c in cases]}
record['actual_skips'] = [c for c in record['cases'] if c['status'] == 'skipped']
record['status'] = 'selected_cases_not_fully_executed' if record['actual_skips'] else 'selected_cases_executed'
with (HERE / 'TORCH-ARTIFACT-REVIEW.json').open('xb') as stream:
    stream.write((json.dumps(record, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps({'status': record['status'], 'collected': len(cases), 'actual_skips': record['actual_skips']}))
