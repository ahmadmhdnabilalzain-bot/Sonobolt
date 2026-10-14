"""Read failed selected connected artifact; execute no project code."""
import hashlib
import importlib.util
import json
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('own_ci_metadata', HERE / 'verify_exact_ci.py')
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
rows = v.api('actions/runs/37862526332/artifacts?per_page=100')['artifacts']
rows = [a for a in rows if a['name'] == 'connected-candidate-verification']
v.require(len(rows) == 1, 'Connected artifact missing or ambiguous.')
a = rows[0]
v.require(a['workflow_run']['id'] == 37862526332 and a['workflow_run']['head_sha'] == v.SHA,
          'Artifact run/commit differs.')
members = v.artifact_bytes(a)
xml = v.unique_member(members, 'connected-candidate-tests.xml')
with (HERE / 'CONNECTED-FAILED-JUNIT.xml').open('xb') as stream:
    stream.write(xml)
cases = list(ET.fromstring(xml).iter('testcase'))
failures = []
for c in cases:
    for kind in ('failure', 'error', 'skipped'):
        child = c.find(kind)
        if child is not None:
            failures.append({'name': c.attrib['name'], 'classname': c.attrib.get('classname'),
                             'kind': kind, 'message': child.attrib.get('message'), 'text': child.text})
record = {'schema': 'selected-connected-failure-review-v1', 'run_id': 37862526332,
          'commit': v.SHA, 'artifact_id': a['id'], 'artifact_digest': a['digest'],
          'xml_sha256': hashlib.sha256(xml).hexdigest(), 'collected': len(cases),
          'outcomes': failures, 'artifact_members': sorted(members)}
with (HERE / 'CONNECTED-ARTIFACT-REVIEW.json').open('xb') as stream:
    stream.write((json.dumps(record, sort_keys=True, indent=2) + '\n').encode())
for name, raw in members.items():
    if '/guarded-' in name and name.endswith('/stdout.txt'):
        with (HERE / 'CONNECTED-GUARD-STDOUT.txt').open('xb') as stream:
            stream.write(raw)
    if '/guarded-' in name and name.endswith('/result.json'):
        with (HERE / 'CONNECTED-GUARD-RESULT.json').open('xb') as stream:
            stream.write(raw)
print(json.dumps({'collected': len(cases), 'outcomes': failures}))
