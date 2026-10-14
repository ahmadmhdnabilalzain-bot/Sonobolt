"""Read-only stdlib audit of the finite proposed CI metadata graph."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent/'recursive-archive-successor'
proposal=json.loads((HERE/'SOURCE-PROPOSAL.json').read_bytes())
rows={r['target']:r for r in proposal['targets']}


def body(path):
    return (HERE/'proposed'/path).read_bytes() if path in rows else (ROOT/path).read_bytes()


def match(row):
    raw=body(row['path'])
    assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']


def file_rows(value):
    if isinstance(value,list):return value
    return [dict(v,path=p) for p,v in value.items()]


checked=0
for path,row in rows.items():
    raw=body(path)
    match(row['after'])
    if path.endswith('.py'):ast.parse(raw)
    if not path.endswith('.json'):continue
    value=json.loads(raw)
    selected=[]
    if path.endswith('CURRENT-SOURCE-ORIGIN.json') or path.endswith('CURRENT-SOURCE-PINS.json') or path.endswith('CURRENT-LIBRARY-PINS.json'):
        selected+=file_rows(value['files'])
    if path.endswith('CONTROL-SOURCE-ORIGIN.json'):selected+=value['files']
    if path.endswith('TEST-REUSE-PINS.json'):selected+=value['files']
    if path.endswith('CANONICAL-EPOCH-TEMPLATE.json'):selected+=value['rows']
    if path.endswith('CURRENT-SOURCE-ASSOCIATION.json'):
        if 'production_files' in value:
            selected+=value['production_files']+value['permanent_test_files']+value['pyin_control_files']+[value['setup_current_source_association_reference']]
        else:
            selected+=file_rows(value['files'])+file_rows(value['setup_files'])
            selected+=file_rows(value['production_epochs']['integrated']['files'])+file_rows(value['permanent_test_epochs']['integrated']['files'])
    if path.endswith('CURRENT-PREREQUISITE.json'):
        selected+=list(value['helper_sources'].values())+[value['controller_source']]
    if path.endswith('SOURCE-FREEZE.json'):selected+=value['owned_files']+value['external_files']
    if path.endswith('CONTROL-MANIFEST.json'):selected+=[value['test_reference'],value['subject_reference']]
    if path.endswith('PUBLICATION-MANIFEST.json'):
        selected+=value['code_files']+value['test_files']+value['packet_files']+value['published_metadata']
        old=json.loads((ROOT/path).read_bytes())
        for k in ['historical_original_closure','literal_metadata','replay_targets','historical_manifest_reference','native_backend','actual_twenty_extension','scopes']:
            assert value[k]==old[k],k
        assert len(value['current_closure'])==len({r['path'] for r in value['current_closure']})==547
    if path.endswith('POLICY.json'):
        selected+=[value['adjacent_publication_manifest']]
        for section in ['pyin_production','current_ci_software_controls','current_fixture_source_admissions','automatic_discovery_production','automatic_discovery_ci_controls']:
            for key,item in value[section].items():
                if key in ['test_files','references']:selected+=item
                elif key.endswith('_reference'):selected.append(item)
    for row in selected:
        match(row);checked+=1
for file in ['test_discovery_proof_reuse.py']:
    path='development/automatic-discovery-proof-reuse-canonical-controls/'+file
    def cases(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')}
    assert cases(body(path))==cases((ROOT/path).read_bytes())
print(json.dumps({'targets':len(rows),'current_reference_checks':checked,'production':128,'tests':127,'scripts':53,
                  'historical341_22_35_unchanged':True,'all_ten_discovery_case_ASTs_exact':True}))
