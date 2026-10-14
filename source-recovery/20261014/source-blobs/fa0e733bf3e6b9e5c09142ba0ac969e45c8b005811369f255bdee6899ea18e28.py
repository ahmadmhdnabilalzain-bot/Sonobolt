"""Model-free exact admission binding check; no execution/merge credit."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def load(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8'))


def prove(record):
    path=record['path'];body=(ROOT/path).read_bytes()
    assert len(body)==record['bytes'] and hashlib.sha256(body).hexdigest()==record['sha256'],path


source=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
assert len(source)==121 and len(tests)==131
for family in ('ci-connected-stems25-current-candidate','ci-selector-stems25-current-candidate','ci-arabic-stems25-current-candidate'):
    value=load('development/'+family+'/CURRENT-SOURCE-ORIGIN.json')
    assert value['production_members']==source and value['permanent_test_members']==tests
    for name,pin in value['files'].items():prove({'path':name,**pin})
for family in ('adjacent-tempo-set-performance-candidate','adjacent-tempo-set-performance-subprocess-candidate','adjacent-tempo-set-twenty-subprocess-candidate'):
    value=load('development/'+family+'/CURRENT-SOURCE-ORIGIN.json')
    assert value['production_source_members']==source and value['permanent_test_members']==tests
    for record in value['files']:prove(record)
for name in ('CONTROL-SOURCE-ORIGIN.json',):
    value=load('development/pyin-production-ci-candidate/'+name)
    assert value['production_source_members']==source and value['permanent_test_members']==tests
    for record in value['files']:prove(record)
value=load('development/discovery-current-ci-candidate/CANONICAL-EPOCH-TEMPLATE.json')
assert value['row_count']==len(value['rows'])==252
assert value['production_source_members']==source and value['permanent_test_members']==tests
for record in value['rows']:prove(record)
value=load('development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json')
for field,members in [('production_epochs',source),('permanent_test_epochs',tests)]:
    assert value[field]['integrated']['members']==members
    for record in value[field]['integrated']['files'].values():prove(record)
manifest=load('development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json')
assert len(manifest['current_closure'])==manifest['current_closure_count']==544
assert len(manifest['code_files'])==335 and len(manifest['test_files'])==131
for field in ('code_files','test_files','published_metadata','packet_files'):
    for record in manifest[field]:prove(record)
pre=load('development/ci-current121131-admission-successor/PREDECESSOR-MANIFEST.json')
for record in pre['files']:
    prove({**record,'path':record['preserved_path']})
    if record['path'].endswith('.py'):ast.parse((ROOT/record['path']).read_text(encoding='utf-8'))
old=load('development/ci-current121131-admission-successor/predecessor/development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json.txt')
for key in ('historical_original_closure','historical_original_closure_count','literal_metadata',
            'native_backend','scopes','replay_targets','historical_manifest_reference'):
    assert manifest[key]==old[key],key
print(json.dumps({'status':'passed_exact_model_free_source_binding_check',
                  'production':121,'permanent_tests':131,'closure':544,'archived_predecessor_files':30,
                  'tests_executed':False,'merge_clearance':False}))
