"""Declare prospective adjacent metadata without installing source overlays."""
from copy import deepcopy
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
OUT=ROOT/'development/pyin-current-adjacent-metadata-proposal'
assert not OUT.exists()
OUT.mkdir()
INTEGRATION=ROOT/'development/pyin-production-integration-candidate'
origin=json.loads((INTEGRATION/'SOURCE-ORIGIN.json').read_bytes())
production=origin['production_epochs']['integrated']['files']
tests=origin['permanent_test_epochs']['integrated']['files']
assert len(production)==116 and len(tests)==125
audio=json.loads((ROOT/'development/pyin-adjacent-current-epoch-candidate/DELTA.json').read_bytes())
architecture=json.loads((ROOT/'development/pyin-adjacent-current-authority-candidate/METADATA-CONTRACT.json').read_bytes())
overlay={v['install_path']:v['overlay'] for v in audio['files']}
overlay.update({v['install_target']:v['proposed'] for v in architecture['source_changes']})
generated={}

def ref(path,name=None):
    raw=path.read_bytes()
    if path.suffix=='.py':ast.parse(raw);compile(raw,str(path),'exec')
    return {'path':name or path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def active(name):
    if name in production:return production[name]
    if name in tests:return tests[name]
    if name in generated:return generated[name]
    if name in overlay:
        value=overlay[name];path=ROOT/value['path'];assert ref(path)==value
        return ref(path,name)
    return ref(ROOT/name)

def write(name,value):
    path=OUT/name;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')
    generated[name]=ref(path,name)
    return generated[name]

library='development/adjacent-tempo-set-performance-candidate'
bridge='development/adjacent-tempo-set-performance-subprocess-candidate'
twenty='development/adjacent-tempo-set-twenty-subprocess-candidate'
old_pins=json.loads((ROOT/bridge/'LIBRARY-PINS.json').read_bytes())
pins=deepcopy(old_pins)
replaced=[r for r in pins['files'] if r['path'] in overlay]
assert len(replaced)==1 and replaced[0]['path']==library+'/test_set_connection.py'
pins['files']=[active(r['path']) if r['path'] in overlay else r for r in pins['files']]
pins['historical_refs']={'original_library_pins':ref(ROOT/bridge/'LIBRARY-PINS.json'),
    'replaced_rows':replaced,'immutable_originals':[ref(ROOT/'development/pyin-adjacent-current-epoch-candidate/originals/test_set_connection.py.txt')],
    'meaning':'Original source_freeze and qualification fields are historical; no current outcome or original-host physical continuity is inherited.'}
write(bridge+'/CURRENT-LIBRARY-PINS.json',pins)
old_prereq=json.loads((ROOT/twenty/'PREREQUISITE.json').read_bytes())
prereq=deepcopy(old_prereq)
prereq['helper_sources']['bridge']=active(bridge+'/test_set_subprocess.py')
prereq['helper_sources']['oracle']=active(library+'/test_set_connection.py')
reversed_prereq=deepcopy(prereq)
for key in ('bridge','oracle'):reversed_prereq['helper_sources'][key]=old_prereq['helper_sources'][key]
assert reversed_prereq==old_prereq
write(twenty+'/CURRENT-PREREQUISITE.json',prereq)

for location in (library,bridge,twenty):
    old_path=ROOT/location/'SOURCE-ORIGIN.json'
    old=json.loads(old_path.read_bytes())
    files={}
    for row in old['files']:
        name=row['path']
        assert name not in files
        if name in production or name in tests or name in overlay:
            files[name]=active(name)
        else:
            assert ref(ROOT/name)==row,('Unexpected old current leaf change',name)
            files[name]=row
    files.update(production);files.update(tests)
    historical=ref(old_path);files[historical['path']]=historical
    if location in (bridge,twenty):
        for name in (bridge+'/authority.py',bridge+'/connection.py',bridge+'/CURRENT-LIBRARY-PINS.json',
                     bridge+'/PREREQUISITE.json',library+'/CURRENT-SOURCE-ORIGIN.json',library+'/test_set_connection.py'):
            files[name]=active(name)
    if location==twenty:
        for name in (twenty+'/CURRENT-PREREQUISITE.json',bridge+'/CURRENT-SOURCE-ORIGIN.json',bridge+'/test_set_subprocess.py'):
            files[name]=active(name)
    own={library:'test_set_connection.py',bridge:'test_set_subprocess.py',twenty:'test_twenty_subprocess.py'}[location]
    files[location+'/'+own]=active(location+'/'+own)
    assert location+'/CURRENT-SOURCE-ORIGIN.json' not in files
    assert set(production)|set(tests)<=set(files)
    write(location+'/CURRENT-SOURCE-ORIGIN.json',{
        'schema':'adjacent-current-source-origin-v1','status':'admitted_current_source_only',
        'production_activation':False,'production_source_members':sorted(production),
        'permanent_test_members':sorted(tests),'historical_origin_reference':historical,
        'files':[files[k] for k in sorted(files)],
        'scope':'Prospective whole116/125 byte authority; old source origins/freezes and actual qualifications stay literal historical evidence, with no current execution credit.'})

manifest={'schema':'pyin-current-adjacent-metadata-proposal-v1','status':'held_prospective_uninstalled_unexecuted',
    'files':[generated[k] for k in sorted(generated)],'production_source_members':116,'permanent_test_members':125,
    'overlays':[{**active(name),'proposal_path':overlay[name]['path']} for name in sorted(overlay)],
    'required_fresh_scopes':{'library_sixteen':16,'library_twenty':1,'process_six':6,'process_twenty':1},
    'historical_prerequisite_change_fields':['helper_sources.bridge','helper_sources.oracle'],
    'canonical_source_mutations':False,'activation':False,'tests_executed':False,'merge_clearance':False}
path=OUT/'PROPOSAL.json'
with path.open('x',encoding='utf-8',newline='\n') as stream:json.dump(manifest,stream,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'proposal':ref(path),'generated':len(generated),'origin_rows':{
    n:len(json.loads((OUT/n/'CURRENT-SOURCE-ORIGIN.json').read_bytes())['files']) for n in (library,bridge,twenty)},
    'scope':'Source metadata AST/hash only, no canonical edits or tests'}))
