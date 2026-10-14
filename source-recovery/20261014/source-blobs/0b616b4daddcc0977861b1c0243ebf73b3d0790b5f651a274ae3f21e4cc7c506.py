"""Explicit current121/131 metadata capture; old acceptance is never inherited."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
BASE = 'development/ci-current121131-admission-successor'


def load(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8'))


def save(name, value):
    (ROOT/name).write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False)+'\n', encoding='utf-8', newline='\n')


def row(name):
    path = ROOT/name
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    assert (before.st_size,before.st_mtime_ns,before.st_ino) == (after.st_size,after.st_mtime_ns,after.st_ino), name
    return {'path':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def refresh(value):
    if isinstance(value,dict):
        if set(('path','bytes','sha256')) <= set(value) and (ROOT/value['path']).is_file():
            return {**value,**row(value['path'])}
        return {name:refresh(item) for name,item in value.items()}
    if isinstance(value,list):
        return [refresh(item) for item in value]
    return value


source = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
assert len(source)==121 and len(tests)==131
new_source = [name for name in source if Path(name).name.startswith('intro_')]
new_tests = [name for name in tests if Path(name).name.startswith('test_intro_')]
assert len(new_source)==len(new_tests)==5
source_rows = [row(name) for name in source]
test_rows = [row(name) for name in tests]

# These fields are strictly historical and must never be refreshed.
def refresh_live_files(value):
    files=value['files']
    if isinstance(files,dict):
        files={name:({**old,**row(name)} if 'path' in old else
                     {key:row(name)[key] for key in ('bytes','sha256')}) for name,old in files.items()}
        for name in source+tests:
            files[name]={key:row(name)[key] for key in ('bytes','sha256')}
    else:
        indexed={old['path']:{**old,**row(old['path'])} for old in files}
        indexed.update({r['path']:r for r in source_rows+test_rows})
        files=[indexed[name] for name in sorted(indexed)]
    value['files']=files
    for field,names in [('production_members',source),('production_source_members',source),
                        ('permanent_test_members',tests)]:
        if field in value:value[field]=names
    value['source_epoch']='current121_source131_tests'
    value['predecessor_reference']=row(BASE+'/PREDECESSOR-MANIFEST.json')
    return value


# Native scope metadata is captured in dependency order.
library='development/adjacent-tempo-set-performance-candidate/CURRENT-SOURCE-ORIGIN.json'
save(library,refresh_live_files(load(library)))
pins='development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-LIBRARY-PINS.json'
value=load(pins);value['files']=refresh(value['files']);save(pins,value)
bridge='development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json'
save(bridge,refresh_live_files(load(bridge)))
prerequisite='development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-PREREQUISITE.json'
value=load(prerequisite)
value['controller_source']=refresh(value['controller_source']);value['helper_sources']=refresh(value['helper_sources'])
save(prerequisite,value)
twenty='development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json'
save(twenty,refresh_live_files(load(twenty)))

# The original private baseline remains literal. Only the canonical integrated
# epoch and reviewed setup leaves are bound to this new source version.
setup_name='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
setup=load(setup_name)
for field,names,rows in [('production_epochs',source,source_rows),('permanent_test_epochs',tests,test_rows)]:
    setup[field]['integrated']={**setup[field]['integrated'],'members':names,
                                'files':{r['path']:r for r in rows}}
for name in setup['setup_files']:
    setup['setup_files'][name]=row(name)
    setup['files'][name]=row(name)
setup['source_epoch']='current121_source131_tests'
save(setup_name,setup)

template_name='development/discovery-current-ci-candidate/CANONICAL-EPOCH-TEMPLATE.json'
template=load(template_name)
template.update(production_source_members=source,permanent_test_members=tests,
                rows=sorted(source_rows+test_rows,key=lambda r:r['path']),row_count=252)
save(template_name,template)
prepare=ROOT/'development/discovery-current-ci-candidate/prepare_epoch.py'
text=prepare.read_text(encoding='utf-8')
text=re.sub(r'TEMPLATE_SHA256 = "[0-9a-f]{64}"',
            'TEMPLATE_SHA256 = "'+row(template_name)['sha256']+'"',text)
prepare.write_text(text,encoding='utf-8',newline='\n')

connected='development/ci-connected-stems25-current-candidate'
for family in ('publisher-reference','transition-diagnostic'):
    name=connected+'/'+family+'-CURRENT-SOURCE-PINS.json'
    value=load(name)
    value['files']={path:{key:row(path)[key] for key in ('bytes','sha256')}
                    for path in value['files']}
    save(name,value)
for family in ('ci-connected-stems25-current-candidate','ci-selector-stems25-current-candidate',
               'ci-arabic-stems25-current-candidate'):
    name='development/'+family+'/CURRENT-SOURCE-ORIGIN.json'
    save(name,refresh_live_files(load(name)))

origin_name='development/pyin-production-ci-candidate/CONTROL-SOURCE-ORIGIN.json'
origin=load(origin_name);origin['files']=refresh(origin['files'])
indexed={r['path']:r for r in origin['files']};indexed.update({r['path']:r for r in source_rows+test_rows})
origin.update(files=[indexed[name] for name in sorted(indexed)],
              production_source_members=source,permanent_test_members=tests,
              source_epoch='current121_source131_tests')
save(origin_name,origin)

policy_name='development/pyin-production-ci-candidate/POLICY.json'
policy=load(policy_name)
for key in ('pyin_production','current_ci_software_controls','automatic_discovery_production',
            'automatic_discovery_ci_controls','current_fixture_source_admissions'):
    policy[key]=refresh(policy[key])
association_name='development/pyin-production-ci-candidate/CURRENT-SOURCE-ASSOCIATION.json'
association=load(association_name)
association.update(production_files=source_rows,permanent_test_files=test_rows,
                   pyin_control_files=policy['pyin_production']['test_files'],
                   setup_current_source_association_reference=row(setup_name),
                   source_epoch='current121_source131_tests')
save(association_name,association)
policy['pyin_production']['current_source_association_reference']=row(association_name)
policy.update(source_count=121,permanent_test_count=131)
policy['adjacent_current_shape'].update(code_files_count=335,current_closure_count=544,
                                       production_count=121,permanent_test_count=131)
policy['adjacent_scope_semantics']=policy['adjacent_scope_semantics'].replace('116/126','121/131')

manifest_name='development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json'
manifest=load(manifest_name)
for field in ('code_files','test_files','published_metadata','packet_files'):
    manifest[field]=refresh(manifest[field])
indexed={r['path']:r for r in manifest['code_files']};indexed.update({r['path']:r for r in source_rows})
manifest['code_files']=[indexed[name] for name in sorted(indexed)]
manifest['test_files']=test_rows
manifest.update(production_members=source,permanent_test_members=tests,
                source_epoch='current121_source131_tests')
live={r['path']:r for field in ('code_files','test_files','published_metadata','packet_files') for r in manifest[field]}
indexed={r['path']:r for r in manifest['current_closure']}
indexed.update(live)
manifest['current_closure']=[indexed[name] for name in sorted(indexed)]
manifest['current_closure_count']=len(indexed)
assert len(manifest['code_files'])==335 and len(indexed)==544
save(manifest_name,manifest)
policy['adjacent_publication_manifest']=row(manifest_name)
save(policy_name,policy)

# Evidence is versioned separately from executable source admission. It grants
# no test or musical acceptance and preserves unchanged guard/case predicates.
predecessor=load(BASE+'/PREDECESSOR-MANIFEST.json')
changes=[]
for old in predecessor['files']:
    now=row(old['path'])
    if (old['bytes'],old['sha256'])!=(now['bytes'],now['sha256']):
        changes.append({'before':old,'after':now})
save(BASE+'/DELTA.json',{
 'schema':'intro-current121131-source-admission-successor-v1',
 'status':'captured_source_only_requires_fresh_tests_and_exact_head_ci',
 'predecessor_reference':row(BASE+'/PREDECESSOR-MANIFEST.json'),
 'production_members':source,'permanent_test_members':tests,
 'added_production':new_source,'added_permanent_tests':new_tests,
 'changed_files':changes,
 'unchanged_predicates':['historical341closure','literal22metadata','nativebackend',
                         'guard600seconds3072MiB256floor1536launch',
                         'connected128caseIDs','adjacent16_1_6_1caseIDs','skipPolicies',
                         'privatebaselineepochs','historicalreceiptbytes'],
 'claims':{'tests_passed':False,'CI_green':False,'musically_accepted':False,'merge_clearance':False}})
for old in predecessor['files']:
    raw=(ROOT/old['preserved_path']).read_bytes()
    assert len(raw)==old['bytes'] and hashlib.sha256(raw).hexdigest()==old['sha256']
old_manifest=json.loads((ROOT/(BASE+'/predecessor/'+manifest_name+'.txt')).read_text())
for key in ('historical_original_closure','historical_original_closure_count','literal_metadata',
            'native_backend','scopes','replay_targets','historical_manifest_reference'):
    assert manifest[key]==old_manifest[key],key
for name in source+tests:
    assert row(name) in source_rows+test_rows, 'Concurrent source edit: '+name
print(json.dumps({'source_count':121,'test_count':131,'closure_count':544,
                  'manifest':row(manifest_name),'changed_predecessor_files':len(changes)},indent=2))
