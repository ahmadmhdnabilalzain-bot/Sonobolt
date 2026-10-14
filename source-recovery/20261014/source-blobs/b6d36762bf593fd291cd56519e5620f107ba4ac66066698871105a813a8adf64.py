"""Author a fail-closed child draft; final admission pin stays None until fresh Qs."""
import ast
import hashlib
import json
from pathlib import Path
import re

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
DRAFT=PREP/'current-family-draft'
state=json.loads((DRAFT/'DRAFT.json').read_bytes())
FAMILY=state['fixed_family_root']
rows={Path(r['path']).name:r for r in state['files']}
original=(PREP/'proposed/child_candidate.py').read_bytes().decode()
source=original.replace("LAUNCHER_RELATIVE = 'development/jamalt-queued-pair-current126-candidate/launcher_candidate.py'",'LAUNCHER_RELATIVE = '+repr(FAMILY+'/launcher_candidate.py'))
for constant,name in [('LAUNCHER_PIN','launcher_candidate.py'),('ALIAS_CONTROLLER_PIN','supervisor_candidate.py')]:
    r=rows[name]
    source,n=re.subn(r'^'+constant+r' = .*$',constant+' = '+repr((r['bytes'],r['sha256'])),source,flags=re.MULTILINE)
    assert n==1
source,n=re.subn(r'^CURRENT_ADMISSION_PIN = .*$','CURRENT_ADMISSION_PIN = None',source,flags=re.MULTILINE);assert n==1
old_driver_pin="(29830,'67d54f6c06fc56b25e35c82a847832988f848f9555e9a0524f0f40678e8af94c')"
assert source.count(old_driver_pin)==1
source=source.replace(old_driver_pin,repr((rows['driver_candidate.py']['bytes'],rows['driver_candidate.py']['sha256'])))
source=source.replace("'jamalt-queued-current116126-source-admission-v1'","'jamalt-discovery-current116126-source-admission-v1'")
start=source.index('    def read_reference(reference):')
end=source.index("    historical = read_reference(declared['historical_release_reference'])",start)
reference_helper='''    def retain_reference(reference):
        if not isinstance(reference, dict) or set(reference) != {'path','bytes','sha256'}:
            raise ValueError('Original metadata reference is malformed.')
        spelling = Path(reference['path'])
        target = spelling if spelling.is_absolute() else project_root/spelling
        if '..' in spelling.parts or target.resolve() != target:
            raise ValueError('Original metadata path is indirect.')
        if not target.is_relative_to(project_root):
            if (not spelling.is_absolute()
                    or declared['exact_tmp_references'].get(str(target)) != reference):
                raise ValueError('Outside-project metadata is not an exact source-admitted record.')
        original = _identity(target)
        if {'bytes':original['size'],'sha256':original['sha256']} != {k:reference[k] for k in ('bytes','sha256')}:
            raise ValueError('Original source-admitted bytes differ.')
        retained.append(original)
        return target, original

    def read_reference(reference):
        target, original = retain_reference(reference)
        buffer, value = _read(target,512*1024)
        if (len(buffer),hashlib.sha256(buffer).hexdigest()) != (original['size'],original['sha256']):
            raise ValueError('Original metadata changed during reading.')
        return value

'''
source=source[:start]+reference_helper+source[end:]
start=source.index('    # The root supplies this one-use reference only after independent actual Q.')
end=source.index('    _verify_rows(retained)',start)
actual_block='''    # Old queued318 evidence stays tied to its original source77008 inventory.
    queued_history = read_reference(declared['historical_queued_code_inventory_reference'])
    if (queued_history['files']['src/djai/automatic_analysis.py'] !=
            {'bytes':77008,'sha256':'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb'}
            or len(queued_history['production_source_members']) != 116):
        raise ValueError('Immutable queued318 historical source epoch differs.')
    queued_hashes = {str(project_root/name):queued_history['files'][name]['sha256']
                     for name in queued_history['production_source_members']}
    epoch = read_reference(declared['current_after_epoch_reference'])
    epoch_rows = {v['path']:{'bytes':v['bytes'],'sha256':v['sha256']} for v in epoch['rows']}
    if (epoch['production_members'] != members or epoch['permanent_test_members'] != test_members
            or len(epoch_rows) != 242
            or any(epoch_rows.get(name) != current_files[name] for name in members+test_members)):
        raise ValueError('Current full116126 epoch differs from admitted canonical source.')
    runtime_ref = {'path':os.environ.get('DJAI_QUEUE_PAIR_QUALIFICATIONS_PATH',''),
                   'bytes':int(os.environ.get('DJAI_QUEUE_PAIR_QUALIFICATIONS_BYTES','0')),
                   'sha256':os.environ.get('DJAI_QUEUE_PAIR_QUALIFICATIONS_SHA256','')}
    if runtime_ref != declared['runtime_qualification_input_reference']:
        raise ValueError('Runtime selection differs from the single source-declared input.')
    runtime = read_reference(runtime_ref)
    roles = ('canonical_queue_ten_history','canonical_discovery_ten',
             'canonical_full_suite','canonical_pyin_twenty_eight')
    if (runtime.get('schema') != 'jamalt-discovery-pair-root-qualification-input-v1'
            or runtime.get('status') != 'root_selected_actual_prerequisites'
            or runtime.get('activation') is not False
            or runtime.get('source_admission_subject') != str(admission_path)
            or set(runtime.get('qualifications',{})) != set(roles)
            or set(declared['actual_qualification_contract']) != set(roles)):
        raise ValueError('The four exact current/history qualification roles are incomplete.')
    for role in roles:
        expected = declared['actual_qualification_contract'][role]
        if runtime['qualifications'][role] != expected['qualification_reference']:
            raise ValueError('Qualification reference differs from its source-declared role.')
        q = read_reference(expected['qualification_reference'])
        if q.get('schema') != expected['schema'] or q.get('status') != expected['status']:
            raise ValueError('Actual qualification role/schema differs: '+role)
        for requirement in expected['required_equalities']:
            value = q
            for key in requirement['keys']: value = value[key]
            if value != requirement['value']:
                raise ValueError('Actual qualification predicate failed: '+role)
        records = q['original_cloud_records']
        if records != expected['original_cloud_records']:
            raise ValueError('Exact original raw qualification references differ.')
        g = read_reference(records[expected['guard_key']])
        if role == 'canonical_queue_ten_history':
            expected_hashes = queued_hashes
        else:
            expected_hashes = {str(Path(expected['guard_source_root'])/name):codes['files'][name]['sha256']
                               for name in members}
            if role != 'canonical_full_suite' and expected['guard_source_root'] != str(project_root):
                raise ValueError('Canonical controls were relabelled to a different source root.')
        if (g.get('status') != 'complete' or g.get('returncode') != 0
                or g.get('limits') != limits or g.get('source_inventory_unchanged') is not True
                or g.get('source_hashes_at_launch') != expected_hashes):
            raise ValueError('Original guard does not bind the exact declared current/history epoch.')
        for field in ('stdout','stderr'):
            _, original = retain_reference(records[expected[field+'_key']])
            if g.get(field+'_sha256') != original['sha256']:
                raise ValueError('Original raw guard stream association differs.')
        target, _ = retain_reference(records[expected['xml_key']])
        if (g['command'] != expected['command']
                or '--junitxml='+str(target) not in expected['command']
                or '--basetemp='+expected['scratch'] not in expected['command']):
            raise ValueError('Actual original command/scratch/XML differ from exact source declaration.')
        for reference in expected['supplementary_json_references']:
            read_reference(reference)
        if role == 'canonical_queue_ten_history':
            if q['selected_queue_test_reference'] != {'path':'tests/test_analysis_obligation_queue.py',**current_files['tests/test_analysis_obligation_queue.py']}:
                raise ValueError('Historical queue10 selected test is no longer byte-identical.')
        elif role == 'canonical_discovery_ten':
            if q['canonical_subject_reference'] != {'path':'src/djai/automatic_analysis.py',**codes['files']['src/djai/automatic_analysis.py']}:
                raise ValueError('Discovery10 does not bind current canonical implementation.')
        elif role == 'canonical_pyin_twenty_eight':
            association = read_reference(q['source_association_reference'])
            associated = {**association['production_epochs']['integrated']['files'],
                          **association['permanent_test_epochs']['integrated']['files']}
            if any(associated.get(name) != {'path':name,**current_files[name]} for name in members+test_members):
                raise ValueError('Strict28 does not bind the complete current116126 source epoch.')
            setup = q['source_association_reference']
            if codes['strict_pyin_setup_files'].get(setup['path']) != {k:setup[k] for k in ('bytes','sha256')}:
                raise ValueError('Strict28 source admission does not match the live setup.')
        else:
            mirror = Path(expected['guard_source_root'])
            if mirror == project_root:
                raise ValueError('The separately qualified mirror must retain its actual source spelling.')
            mirror_members = sorted(p.relative_to(mirror).as_posix() for p in (mirror/'src/djai').glob('*.py'))
            mirror_tests = sorted(p.relative_to(mirror).as_posix() for p in (mirror/'tests').rglob('*.py'))
            if mirror_members != members or mirror_tests != test_members:
                raise ValueError('Original mirror full116126 membership differs from canonical source.')
            mirror_rows = expected['mirror_source_rows']
            if mirror_rows != [{'path':str(mirror/name),**current_files[name]} for name in members+test_members]:
                raise ValueError('Mirror rows are not exact byte copies of the complete canonical epoch.')
            for reference in mirror_rows: retain_reference(reference)
'''
source=source[:start]+actual_block+source[end:]
def functions(raw):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
old_functions=functions(original);new_functions=functions(source)
changed=[name for name in old_functions if old_functions[name]!=new_functions[name]]
assert changed==['_admit_default_release']
ast.parse(source);compile(source,'child_candidate.py','exec')
body=source.encode()
path=DRAFT/'child_candidate.UNSEALED.py.txt'
with path.open('xb') as stream:stream.write(body)
receipt={'schema':'discovery-natural-child-unsealed-source-draft-v1','status':'not_dispatchable_admission_pin_None','path':path.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'changed_function_ASTs':changed,'same_existing_grant_and_default_operation_functions':True,'fixed_family_root':FAMILY,'pending_actual_fullsuite_Q':True,'target_imports':False,'cloud_calls':False,'numerical_execution':False}
with (DRAFT/'CHILD-DRAFT.json').open('x',encoding='utf-8') as stream:json.dump(receipt,stream,sort_keys=True,indent=2);stream.write('\n')
print(json.dumps(receipt))
