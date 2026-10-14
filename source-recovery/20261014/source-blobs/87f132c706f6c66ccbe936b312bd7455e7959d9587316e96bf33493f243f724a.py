"""Finite source-only128/127 CI admission migration; never imports target code."""
import ast
import copy
import difflib
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE/'recursive-archive-successor'
CI = 'development/pyin-production-ci-candidate/'
PRIVATE = 'development/pyin-production-integration-candidate/'
DISC = 'development/discovery-current-ci-candidate/'
CONTROL = 'development/automatic-discovery-proof-reuse-canonical-controls/'
LIB = 'development/adjacent-tempo-set-performance-candidate/'
BRIDGE = 'development/adjacent-tempo-set-performance-subprocess-candidate/'
TWENTY = 'development/adjacent-tempo-set-twenty-subprocess-candidate/'
ARABIC = 'development/ci-arabic-stems25-current-candidate/'
CONNECTED = 'development/ci-connected-stems25-current-candidate/'
SELECTOR = 'development/ci-selector-stems25-current-candidate/'
produced = {}
held = {}
changes = {}


def identity(path, raw):
    return {'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def read(path):
    raw = (ROOT/path).read_bytes()
    if path in held:
        assert held[path] == raw
    held[path] = raw
    return raw


def original(path):
    return json.loads(read(path))


def ref(path):
    return identity(path,produced[path] if path in produced else read(path))


def add(path, raw, reason):
    assert path not in produced
    produced[path] = raw
    changes[path] = reason


def put(path, value, reason):
    add(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode(),reason)


def text(path, transforms=(), *, counts=False, recursive=False, reason='Current complete recursive128 production/127 permanent test admission.'):
    before = read(path).decode()
    after = before
    if counts:
        for old,new in [(116,128),(126,127),(242,255)]:
            after = re.sub(r'\b'+str(old)+r'\b',str(new),after)
        after = after.replace('current116_source126_tests','current128_source127_tests')
        after = after.replace('current116','current128').replace('Current116','Current128')
        after = after.replace('canonical116/126','canonical128/127').replace('permanent126','permanent127')
        # Test function names are stable selected identities, even if historical
        # names mention the old source count. Only their count/data setup changes.
        old_defs = re.findall(r'^def (test_\w+)\(',before,re.M)
        new_defs = re.findall(r'^def (test_\w+)\(',after,re.M)
        for old,new in zip(old_defs,new_defs):
            after = after.replace('def '+new+'(','def '+old+'(')
    if recursive:
        lines = after.splitlines(keepends=True)
        for i,line in enumerate(lines):
            if re.search(r"\((?:ROOT|root)\s*/\s*['\"]src/djai['\"]",line):
                lines[i] = line.replace('.glob(','.rglob(')
        after = ''.join(lines)
    for old,new in transforms:
        assert after.count(old) == 1, (path,old[:100],after.count(old))
        after = after.replace(old,new,1)
    assert after != before,path
    ast.parse(after)
    add(path,after.encode(),reason)


def active(row):
    return {**row,**ref(row['path'])} if row['path'] in produced else copy.deepcopy(row)


def refresh_files(value, extra=()):
    value = copy.deepcopy(value)
    rows = value['files']
    if isinstance(rows,list):
        mapping = {r['path']:active(r) for r in rows}
        for row in extra:mapping[row['path']] = row
        value['files'] = [mapping[p] for p in sorted(mapping)]
    else:
        mapping = {p:{k:v for k,v in active(dict(row,path=p)).items() if k!='path'} for p,row in rows.items()}
        for row in extra:mapping[row['path']] = {k:v for k,v in row.items() if k!='path'}
        value['files'] = {p:mapping[p] for p in sorted(mapping)}
    return value


def main():
    foundation_path = '.runtime/canonical128-isolated-installation-preparation/MANIFEST.json'
    foundation = original(foundation_path)
    assert ref(foundation_path)['sha256']=='8d0a63a70d181dcd1809d6a362d05c840fd917e76086e34e128d6d4818e3c098'
    for row in foundation['targets']:
        raw=read(row['after']['path'])
        assert identity(row['after']['path'],raw)==row['after']
        add(row['target'],raw,'Previously reviewed21-file foundation; genuine public refusal becomes a durable permanent test.')
    sources=foundation['production_members'];tests=foundation['permanent_test_members'];scripts=foundation['script_members']
    assert (len(sources),len(tests),len(scripts))==(128,127,53)
    # These are executable current consumers only. Frozen historical/private
    # comparators, original qualification receipts and replay metadata are untouched.
    counted = [PRIVATE+'tests/conftest.py',PRIVATE+'tests/test_pyin_implementation_closure.py',
        CONTROL+'test_discovery_proof_reuse.py',CI+'qualify.py',CI+'prepare_current_ci.py',
        CI+'test_current_gate_controls.py',CI+'test_discovery_gate_controls.py',
        LIB+'reuse.py',LIB+'test_set_connection.py',BRIDGE+'authority.py',BRIDGE+'controller.py',
        BRIDGE+'test_set_subprocess.py',TWENTY+'test_twenty_subprocess.py',
        ARABIC+'conftest.py',SELECTOR+'conftest.py']
    for path in counted:
        text(path,counts=True,recursive=True)
    for path in ['scripts/run_guarded_check.py','scripts/verify_native_mix.py','scripts/verify_autonomous_mix.py']:
        text(path,recursive=True,reason='Include every nested production module in original launch/final source hashing; guard caps and genuine public positive expectations unchanged.')
    for path in ['scripts/verify_native_mix.py','scripts/verify_autonomous_mix.py']:
        raw=produced.pop(path).decode();changes.pop(path)
        assert raw.count('archive/Path(name).name')==(3 if path.endswith('verify_native_mix.py') else 2)
        raw=raw.replace('archive/Path(name).name','archive/Path(name).relative_to(ROOT)')
        if path.endswith('verify_native_mix.py'):
            old="    for name in before:\n        shutil.copy2(name, archive/Path(name).relative_to(ROOT))"
            new="    for name in before:\n        saved=archive/Path(name).relative_to(ROOT);saved.parent.mkdir(parents=True,exist_ok=True)\n        shutil.copy2(name, saved)"
        else:
            old="    for name in before:\n        path = Path(name)\n        shutil.copy2(path, archive/path.name)"
            new="    for name in before:\n        path = Path(name);saved=archive/path.relative_to(ROOT)\n        saved.parent.mkdir(parents=True,exist_ok=True)\n        shutil.copy2(path, saved)"
        assert raw.count(old)==1,path
        raw=raw.replace(old,new)
        add(path,raw.encode(),'Recursive128 inventory and collision-free repository-relative source archive; all original native/public positive oracles and hash checks retained.')
    context='development/generated-intro-public-connection-candidate/test_public_connection.py'
    text(context,[("    for path in sorted((ROOT/'src/djai').glob('*.py')):\n        saved=archive/path.name;saved.write_bytes(path.read_bytes())\n        assert ref(saved)['sha256']==ref(path)['sha256']\n        inventory.append({'path':str(path),'sha256':ref(path)['sha256'],'archive_path':str(saved)})",
        "    from djai.pyin_frontend import _read_source\n    source_root=ROOT/'src/djai'\n    for path in sorted(source_root.rglob('*.py')):\n        original=_read_source(path)\n        saved=archive/path.relative_to(source_root);saved.parent.mkdir(parents=True,exist_ok=True)\n        with saved.open('xb') as stream:stream.write(path.read_bytes())\n        _read_source(path,original);archived=_read_source(saved)\n        assert archived['sha256']==original['sha256']\n        inventory.append({'path':str(path),'sha256':original['sha256'],'archive_path':str(saved),\n            'source_original':original,'archive_original':archived})")],
        reason='Controlled inherited-context fixture now captures the genuine recursive128 source/archive physical records required by ExecutionContext; original positive, negative and PCM oracles unchanged.')
    reuse=original(LIB+'TEST-REUSE-PINS.json');reuse['files']=[active(r) for r in reuse['files']]
    put(LIB+'TEST-REUSE-PINS.json',reuse,'Exact updated inherited-context setup source pin; source fixture and role mapping unchanged.')
    # Keep the real public refusal assertion mandatory in the original Base gate.
    path=CI+'qualify.py';raw=produced.pop(path).decode();changes.pop(path)
    old="item['tests'] = junit(unique(members, 'base-tests.xml'), required=EFFECTS,"
    new="item['tests'] = junit(unique(members, 'base-tests.xml'), required=EFFECTS | {'test_public_controller_refuses_unqualified_natural_entries_without_render'},"
    assert raw.count(old)==1;raw=raw.replace(old,new)
    add(path,raw.encode(),'Current128/127/255 admission; require genuine new public refusal case PASS, retaining all existing native/public positive requirements.')
    # New current canonical255 source/test template. changed_rows retains its
    # discovery-specific subject meaning; complete foundation changes are separate.
    template=original(DISC+'CANONICAL-EPOCH-TEMPLATE.json')
    template.update(production_source_members=sources,permanent_test_members=tests,row_count=255,
                    rows=[ref(p) for p in sorted(sources+tests)])
    put(DISC+'CANONICAL-EPOCH-TEMPLATE.json',template,'Fresh complete255 current source/test snapshot; old242 template preserved in originals.')
    control=original(CONTROL+'CONTROL-MANIFEST.json')
    control['test_reference']=ref(CONTROL+'test_discovery_proof_reuse.py')
    control['scope']='Current128/127 source admission with the same ten controlled software cases; original command/history remain provenance, no inherited execution.'
    put(CONTROL+'CONTROL-MANIFEST.json',control,'Same ten cases and historical subject/Q; updated setup source pin only.')
    freeze=original(CONTROL+'SOURCE-FREEZE.json')
    freeze['owned_files']=[active(r) for r in freeze['owned_files']]
    put(CONTROL+'SOURCE-FREEZE.json',freeze,'Seven-row setup freeze updated only for current manifest and count-only fixture; external historical rows unchanged.')
    text(DISC+'prepare_epoch.py',[('38467df2f203add7fdf52fbbaa98b9fedd531b4100071d45adb179492b8bc2e7',ref(DISC+'CANONICAL-EPOCH-TEMPLATE.json')['sha256']),
        ('f7a589bd018c1e13f0d18d19848e3f22b2496849a12f1c16e806692bc3fbbebd',ref(CONTROL+'SOURCE-FREEZE.json')['sha256'])],counts=True,recursive=True)
    setup=original(PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json')
    for key,names in [('production_epochs',sources),('permanent_test_epochs',tests)]:
        setup[key]['integrated']={'members':names,'files':{p:ref(p) for p in names}}
    setup['setup_files']={p:ref(p) for p in setup['setup_files']}
    setup['files']={p:active(r) for p,r in setup['files'].items()}
    setup['semantics']='Current canonical integrated epoch is projected128/127 and must match every row and recursive member. Baseline and private historical epochs remain literal; no old-result inheritance.'
    put(PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json',setup,'Strict28 current complete128/127 setup, preserving historical baseline and private origin.')
    # Current active metadata graph, in dependency order. All historical keys
    # outside explicitly current files/member fields retain literal values.
    extras=[ref(p) for p in sorted(sources+tests)]
    def origin(path):
        value=refresh_files(original(path),extras)
        for key in ['production_source_members','production_members']:
            if key in value:value[key]=sources
        value['permanent_test_members']=tests
        if 'scope' in value:
            value['scope']=value['scope'].replace('current116','current128').replace('116/126','128/127').replace('permanent126','permanent127')
        put(path,value,'Fresh current128/127 closure; retained historical origin and qualifications unchanged.')
    origin(LIB+'CURRENT-SOURCE-ORIGIN.json')
    put(BRIDGE+'CURRENT-LIBRARY-PINS.json',refresh_files(original(BRIDGE+'CURRENT-LIBRARY-PINS.json')),'Current library helper pins; historical source records unchanged.')
    origin(BRIDGE+'CURRENT-SOURCE-ORIGIN.json')
    value=original(TWENTY+'CURRENT-PREREQUISITE.json')
    value['helper_sources']={k:active(r) for k,r in value['helper_sources'].items()}
    value['controller_source']=active(value['controller_source'])
    put(TWENTY+'CURRENT-PREREQUISITE.json',value,'Current helper/controller pins only; original20 prerequisite result retained.')
    origin(TWENTY+'CURRENT-SOURCE-ORIGIN.json')
    origin(ARABIC+'CURRENT-SOURCE-ORIGIN.json')
    for path in [CONNECTED+'publisher-reference-CURRENT-SOURCE-PINS.json',CONNECTED+'transition-diagnostic-CURRENT-SOURCE-PINS.json']:
        put(path,refresh_files(original(path),extras),'Fresh complete current source/test pins for existing controlled Connected fixture; no natural acceptance.')
    origin(CONNECTED+'CURRENT-SOURCE-ORIGIN.json')
    origin(SELECTOR+'CURRENT-SOURCE-ORIGIN.json')
    # Publication member count is derived from the closed explicit old lists plus
    # the12 new modules and one new permanent test, then fixed as literals.
    manifest=original(CI+'PUBLICATION-MANIFEST.json')
    old_manifest=copy.deepcopy(manifest)
    code_paths=sorted(set(r['path'] for r in manifest['code_files'])|set(sources))
    assert len(code_paths)==342
    closure_paths=set(code_paths+tests+[r['path'] for r in manifest['published_metadata']]
                      +[r['path'] for r in manifest['packet_files']]+[r['path'] for r in manifest['literal_metadata']])
    assert len(closure_paths)==547
    path=CI+'prepare_current_ci.py';raw=produced.pop(path).decode();changes.pop(path)
    assert raw.count('CURRENT_CLOSURE_COUNT = 534')==raw.count('CURRENT_CODE_FILES_COUNT = 330')==1
    raw=raw.replace('CURRENT_CLOSURE_COUNT = 534','CURRENT_CLOSURE_COUNT = 547').replace('CURRENT_CODE_FILES_COUNT = 330','CURRENT_CODE_FILES_COUNT = 342')
    add(path,raw.encode(),'Exact547 current closure/342 code files and recursive128/127 membership; immutable341/22/35 history retained.')
    value=original(CI+'CONTROL-SOURCE-ORIGIN.json')
    control_paths=sorted(set(r['path'] for r in value['files'])|set(sources+tests))
    value['files']=[ref(p) for p in control_paths]
    value['production_source_members']=sources;value['permanent_test_members']=tests
    put(CI+'CONTROL-SOURCE-ORIGIN.json',value,'Complete current255 plus exact qualifier/setup/test sources; no historical outcome changes.')
    value=original(CI+'CURRENT-SOURCE-ASSOCIATION.json')
    value['production_files']=[ref(p) for p in sources];value['permanent_test_files']=[ref(p) for p in tests]
    value['pyin_control_files']=[active(r) for r in value['pyin_control_files']]
    value['setup_current_source_association_reference']=ref(PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json')
    put(CI+'CURRENT-SOURCE-ASSOCIATION.json',value,'Current strict28 commit association; historical origin/adjacent manifest unchanged.')
    manifest['code_files']=[ref(p) for p in code_paths]
    for key in ['published_metadata','packet_files']:
        manifest[key]=[active(r) for r in manifest[key]]
    manifest['test_files']=[ref(p) for p in tests]
    manifest['production_members']=sources;manifest['permanent_test_members']=tests
    allrows={}
    for key in ['code_files','test_files','published_metadata','packet_files','literal_metadata']:
        for row in manifest[key]:
            row={k:row[k] for k in ('path','bytes','sha256')}
            assert row['path'] not in allrows or allrows[row['path']]==row
            allrows[row['path']]=row
    assert set(allrows)==closure_paths
    manifest['current_closure']=[allrows[p] for p in sorted(allrows)];manifest['current_closure_count']=547
    for key in ['historical_original_closure','historical_manifest_reference','historical_original_closure_count',
                'literal_metadata','replay_targets','native_backend','scopes','actual_twenty_extension']:
        assert manifest[key]==old_manifest[key],key
    put(CI+'PUBLICATION-MANIFEST.json',manifest,'Closed current547 snapshot; historical341+22 literal metadata+35 replay targets exact.')
    policy=original(CI+'POLICY.json')
    policy['source_count']=128;policy['permanent_test_count']=127
    policy['adjacent_current_shape'].update(production_count=128,permanent_test_count=127,current_closure_count=547,code_files_count=342)
    policy['adjacent_scope_semantics']=policy['adjacent_scope_semantics'].replace('current116/126','current128/127')
    policy['adjacent_publication_manifest']=ref(CI+'PUBLICATION-MANIFEST.json')
    for key in ['test_files']:
        policy['pyin_production'][key]=[active(r) for r in policy['pyin_production'][key]]
    policy['pyin_production']['current_source_association_reference']=ref(CI+'CURRENT-SOURCE-ASSOCIATION.json')
    policy['pyin_production']['setup_current_source_association_reference']=ref(PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json')
    policy['current_ci_software_controls']['test_files']=[active(r) for r in policy['current_ci_software_controls']['test_files']]
    policy['current_ci_software_controls']['source_origin_reference']=ref(CI+'CONTROL-SOURCE-ORIGIN.json')
    policy['current_fixture_source_admissions']['references']=[active(r) for r in policy['current_fixture_source_admissions']['references']]
    for key in ['references']:
        policy['automatic_discovery_production'][key]=[active(r) for r in policy['automatic_discovery_production'][key]]
    policy['automatic_discovery_production']['freeze_reference']=ref(CONTROL+'SOURCE-FREEZE.json')
    policy['automatic_discovery_production']['template_reference']=ref(DISC+'CANONICAL-EPOCH-TEMPLATE.json')
    policy['automatic_discovery_ci_controls']['test_files']=[active(r) for r in policy['automatic_discovery_ci_controls']['test_files']]
    assert isinstance(policy['case_counts']['base'],int)
    policy['case_counts']['base']+=1
    policy['count_provenance']='Prospective current Base adds exactly one durable genuine public refusal case to the prior selected collection. Full prospective suite actually1635/1630PASS/same5skips is separately qualified; no future CI success or natural positive acceptance is inferred. All mandatory native/public positive gates remain unchanged and may refuse under the current unqualified natural policy.'
    put(CI+'POLICY.json',policy,'Current source hashes/counts and one durable Base refusal case; mandatory positive gates and skip rules unchanged.')
    text(CI+'discover_and_qualify.py',[(hashlib.sha256(read(CI+'qualify.py')).hexdigest(),ref(CI+'qualify.py')['sha256']),
        (hashlib.sha256(read(CI+'POLICY.json')).hexdigest(),ref(CI+'POLICY.json')['sha256'])],reason='Exact qualifier and policy bootstrap pins only.')
    path='.github/workflows/verify.yml';raw=read(path)
    old=hashlib.sha256(read(CI+'PUBLICATION-MANIFEST.json')).hexdigest().encode()
    assert raw.count(old)==1
    add(path,raw.replace(old,ref(CI+'PUBLICATION-MANIFEST.json')['sha256'].encode()),'Exact current adjacent manifest pin only; all selected jobs, flags, commands and positive behavior gates unchanged.')
    # Source-only validations: no imports, target tests, cloud calls or Git changes.
    for path,raw in produced.items():
        if path.endswith('.py'):ast.parse(raw)
    for path,raw in held.items():assert (ROOT/path).read_bytes()==raw,path
    targets=[]
    for path,raw in sorted(produced.items()):
        output=OUT/'proposed'/path;output.parent.mkdir(parents=True,exist_ok=True)
        with output.open('xb') as stream:stream.write(raw)
        before=read(path) if (ROOT/path).exists() else None
        if before is not None:
            saved=OUT/'originals'/(path+'.txt');saved.parent.mkdir(parents=True,exist_ok=True)
            with saved.open('xb') as stream:stream.write(before)
        diff=''.join(difflib.unified_diff((before or b'').decode().splitlines(keepends=True),raw.decode().splitlines(keepends=True),fromfile='a/'+path,tofile='b/'+path))
        dp=OUT/'diffs'/(path+'.patch');dp.parent.mkdir(parents=True,exist_ok=True)
        with dp.open('xb') as stream:stream.write(diff.encode())
        targets.append({'target':path,'before':identity(path,before) if before is not None else None,
            'after':identity(path,raw),'proposed':identity(output.relative_to(ROOT).as_posix(),raw),'reason':changes[path]})
    epoch={'schema':'prospective-canonical128-permanent127-script53-epoch-v1','status':'source_only_not_executed',
        'production_members':sources,'permanent_test_members':tests,'script_members':scripts,
        'rows':[ref(p) for p in sorted(sources+tests+scripts)],'row_count':308}
    proposal={'schema':'canonical128-current-ci-source-proposal-v1','status':'inactive_source_requires_peer_and_exact_head_CI',
        'foundation_reference':ref(foundation_path),'target_count':len(targets),'targets':targets,
        'current_counts':{'production':128,'permanent_tests':127,'scripts':53,'epoch':308,'discovery_epoch':255,'code_files':342,'publication_closure':547},
        'historical_preservation':{'original_closure':341,'literal_metadata':22,'replay_targets':35,'old_116_receipts_relabelled':False},
        'anticipated_behavior_conflicts':['Mandatory genuine Native/public positive completion gates remain unchanged. Current default natural observer refuses playable output, so those gates may fail. This packet supplies source admission and reviewability, not readiness or main-merge clearance.'],
        'claims':{'target_imports':False,'tests_run':False,'cloud':False,'canonical_changed':False,'CI_success':False,'natural_positive':False},
        'actual_fullsuite_reference':ref('.runtime/canonical128-fixture-full-regression-actual-independent/QUALIFIED.json')}
    for name,value in [('SOURCE-PROPOSAL.json',proposal),('PROSPECTIVE-EPOCH.json',epoch)]:
        raw=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
        with (OUT/name).open('xb') as stream:stream.write(raw)
        print(json.dumps(identity((OUT/name).relative_to(ROOT).as_posix(),raw)))


if __name__=='__main__':main()
