"""Source/metadata builder only. Never imports or invokes candidate modules."""
from pathlib import Path
import ast
import copy
import hashlib
import json
import re
import uuid
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = Path(__file__).parent
PACKET = BASE/'packet'
OLD = ROOT/'.runtime/pulse-natural-connected-guard-preparation/current-boot-successor'
NATURAL = ROOT/'.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor'
BRIDGE = ROOT/'.runtime/automatic-learned-rhythm-bridge-preparation/runtime-closure-successor/fixture-identity-successor'
LEARNED = ROOT/'.runtime/customer-readiness-next-step/natural-learned-selection-successor'
FIXTURE = ROOT/'.runtime/automatic-learned-rhythm-bridge-preparation/prospective-eight-fixture'
QUEUE = ROOT/'.runtime/automatic-learned-rhythm-bridge-preparation/prospective-eight-queue'
ATTEMPT = 'fdf3034248a341579291006e1867b33f'
REMOTE = '/tmp/djai-learned-producer-union-'+ATTEMPT
SELF = '/tmp/dispatch_learned_producer_union_once_'+ATTEMPT+'.py'
ARCHIVE = '/tmp/learned-producer-union-source-'+ATTEMPT+'.zip'


def rawref(path):
    body = path.read_bytes()
    try:
        name = path.relative_to(ROOT).as_posix()
    except ValueError:
        name = path.as_posix()
    return {'path': name, 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def readref(row):
    path = Path(row['path'])
    if not path.is_absolute(): path = ROOT/path
    assert rawref(path) == row, row['path']
    return path.read_bytes()


def write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream: stream.write(body)


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()


original = json.loads((NATURAL/'packet/SOURCE-FREEZE.json').read_bytes())
files = {}
for row in original['owned_files']:
    prefix = NATURAL.relative_to(ROOT).as_posix()+'/packet/'
    assert row['path'].startswith(prefix)
    files[row['path'][len(prefix):]] = readref(row)
for row in original['canonical_external_files']: readref(row)
assert len(files) == 143
lineage = []
for component in (BRIDGE, LEARNED):
    proposal = json.loads((component/'SOURCE-PROPOSAL.json').read_bytes())
    for row in proposal['targets']:
        target = row['target']
        if row.get('before') is not None:
            assert files[target] == readref(row['before'])
        else:
            assert target not in files
        files[target] = readref(row['after'])
        lineage.append({'target': target, 'source': row['after']})
learned_freeze = json.loads((LEARNED/'SOURCE-FREEZE.json').read_bytes())
for row in learned_freeze['owned_files']:
    if '/tests/' in row['path']:
        name = 'tests/'+Path(row['path']).name
        body = readref(row)
        if name in files: assert files[name] == body
        else:
            files[name] = body
            lineage.append({'target': name, 'source': row})
for component in (FIXTURE, QUEUE):
    proposal = json.loads((component/'SOURCE-PROPOSAL.json').read_bytes())
    assert proposal['target'] not in files
    files[proposal['target']] = readref(proposal['after'])
    lineage.append({'target': proposal['target'], 'source': proposal['after']})
assert len(files) == 150
sources = sorted(n for n in files if n.startswith('src/djai/') and n.endswith('.py'))
tests = sorted(n for n in files if n.startswith('tests/') and n.endswith('.py'))
assert len(sources) == 139 and len(tests) == 9
for name, body in files.items():
    if name.endswith('.py'): ast.parse(body)
    write(PACKET/name, body)
selected = ['tests/test_automatic_analysis.py', 'tests/test_analysis_obligation_queue.py',
            'tests/test_learned_rhythm_bridge.py', 'tests/test_natural_learned_observation.py',
            'tests/test_natural_learned_producer.py']
expected = []
for name in selected:
    for node in ast.parse(files[name]).body:
        if not isinstance(node, ast.FunctionDef) or not node.name.startswith('test_'): continue
        parameters = [d for d in node.decorator_list if isinstance(d, ast.Call)
                      and isinstance(d.func, ast.Attribute) and d.func.attr == 'parametrize']
        assert len(parameters) <= 1
        suffixes = ['']
        if parameters:
            assert not parameters[0].keywords
            values = ast.literal_eval(parameters[0].args[1])
            suffixes = ['['+'-'.join(str(v) for v in (value if isinstance(value, tuple) else (value,)))+']' for value in values]
        expected.extend({'classname': name[:-3].replace('/', '.'), 'name': node.name+suffix} for suffix in suffixes)
assert len(expected) == 69 and len({(r['classname'], r['name']) for r in expected}) == 69
freeze = {**original, 'owned_files': [rawref(PACKET/name) for name in sorted(files)],
          'candidate_source_members': sources, 'candidate_test_members': tests,
          'component_proposals': [rawref(folder/'SOURCE-PROPOSAL.json') for folder in (NATURAL, BRIDGE, LEARNED, FIXTURE, QUEUE)]}
write(PACKET/'SOURCE-FREEZE.json', encoded(freeze))
plan = json.loads((OLD/'COMMAND-MANIFEST.json').read_bytes())
old_remote = plan['candidate_root']
plan.update(schema='learned-producer-sixty-nine-command-v1', attempt=ATTEMPT,
    candidate_root=REMOTE, expected_cases=expected, expected_count=69,
    maximum_final_renders=0, maximum_create_mix_calls=1, maximum_optional_model_calls=0,
    controlled_residual_adapter_calls=2,
    source_freeze_reference=rawref(PACKET/'SOURCE-FREEZE.json'),
    author_archive_reference=None,
    source_peer_reference=None,
    source_scope={'canonical_source':116,'canonical_tests':126,'canonical_scripts':53,
                  'candidate_python':139,'author_owned_rows':150,'author_external_rows':295,'author_archive_members':151},
    scope='Sixty-nine controlled queue, learned observation binding and genuine producer orchestration cases; synthetic model/runtime/calibration/query fixtures, no real inference or final renders. First17 natural renderer/refusal controls remain separately held. No natural quality or public-positive acceptance.',
    component_proposals=freeze['component_proposals'])
child = ['/workspaces/djai-engine/.venv/bin/python','-B','-m','pytest','-q','-vv','-c',REMOTE+'/pytest.ini',
         '--rootdir='+REMOTE,*[REMOTE+'/'+name for name in selected],'--import-mode=prepend','-p','no:cacheprovider',
         '--basetemp='+REMOTE+'/pytest-temp','--junitxml='+REMOTE+'/tests.xml']
plan['child_argv'] = child
plan['guard_argv'] = ['/workspaces/djai-engine/.venv/bin/python','-I','-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py',
                      '--minimum-launch-mib','1536','--wait-headroom-seconds','0','--',*child]
plan['environment'] = {k:v.replace(old_remote, REMOTE) for k,v in plan['environment'].items()}
plan['duration_seconds'] = None
plan['sources_per_create_mix'] = 2
write(PACKET/'COMMAND-MANIFEST.json', encoded(plan))
payload = {**files, 'SOURCE-FREEZE.json': (PACKET/'SOURCE-FREEZE.json').read_bytes(),
           'COMMAND-MANIFEST.json': (PACKET/'COMMAND-MANIFEST.json').read_bytes()}
names = sorted(payload)
assert len(names) == 152
with zipfile.ZipFile(BASE/'SOURCE152.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
    for name in names:
        info=zipfile.ZipInfo(name,date_time=(2026,10,10,0,0,0)); info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
        archive.writestr(info,payload[name])
with zipfile.ZipFile(BASE/'SOURCE152.zip') as archive:
    assert archive.namelist()==names and archive.testzip() is None
    assert all(archive.read(name)==payload[name] for name in names)

operator = (OLD/'dispatch_once.py').read_text(encoding='utf-8')
old_operator = operator
def replace(old, new, count=1):
    global operator
    assert operator.count(old) == count, (old, operator.count(old), count)
    operator=operator.replace(old,new)

def constant(name, value):
    global operator
    replacement=name+'='+('Path('+repr(value)+')' if name in ('HERE','SELF','ARCHIVE') else repr(value))
    operator,count=re.subn(r'^'+name+r'=.*$',lambda m:replacement,operator,count=1,flags=re.M)
    assert count==1

constant('HERE',REMOTE);constant('SELF',SELF);constant('ARCHIVE',ARCHIVE);constant('ATTEMPT',ATTEMPT)
constant('LOCAL_PACKET_PREFIX',PACKET.relative_to(ROOT).as_posix()+'/')
for prefix,path in [('FREEZE',PACKET/'SOURCE-FREEZE.json'),('MANIFEST',PACKET/'COMMAND-MANIFEST.json'),('ARCHIVE',BASE/'SOURCE152.zip')]:
    row=rawref(path);constant(prefix+'_BYTES',row['bytes']);constant(prefix+'_SHA',row['sha256'])
constant('ZIP_NAMES',names);constant('EXPECTED_CASES',expected)
replace('One fresh union17 guard; root alone invokes; no natural calibration claim.',
        'One fresh learned producer69 guard; root alone invokes; no model calibration claim.')
operator=operator.replace('pulse-natural-seventeen','learned-producer-sixty-nine')
operator=operator.replace('PULSE_NATURAL_SEVENTEEN','LEARNED_PRODUCER_SIXTY_NINE')
replace('len(ZIP_NAMES)==145 and len(set(ZIP_NAMES))==145','len(ZIP_NAMES)==152 and len(set(ZIP_NAMES))==152')
replace("len(freeze['owned_files'])==143","len(freeze['owned_files'])==150")
replace("len({r['path'] for r in rows})==145","len({r['path'] for r in rows})==152")
replace('len(EXPECTED_CASES)==17','len(EXPECTED_CASES)==69')
replace("plan['maximum_final_renders']==3 and plan['maximum_create_mix_calls']==4","plan['maximum_final_renders']==0 and plan['maximum_create_mix_calls']==1")
replace('len(candidate_sources)==137 and len(candidate_tests)==4','len(candidate_sources)==139 and len(candidate_tests)==9')
replace("str(HERE/'tests/test_pulse_lattice.py'),str(HERE/'tests/test_natural_execution.py'),str(HERE/'tests/test_natural_default_refusal.py'),",
        ','.join("str(HERE/"+repr(name)+")" for name in selected)+',')
replace("'--import-mode=importlib'","'--import-mode=prepend'")
replace("'candidate_rows':143","'candidate_rows':150")
replace("'candidate_source_count':137","'candidate_source_count':139")
replace('assert len(core_paths)<=4','assert len(core_paths)<=1')
replace("'Software-only fake-calibration positives, genuine empty catalogue refusal, shared-model consistency; no natural calibration/parent-positive/production acceptance.'",repr(plan['scope']))
needle="        for leaf in ('RESERVATION.json','RUNTIME.json','DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):"
extra="""        # The genuine producer control emits these ten fixed software metadata
        # leaves. Retain no waveform; failed cases may omit them. Direct test
        # directory ownership avoids pytest's current symlink aliases.
        producer_cases=[]
        if os.path.lexists(basetemp):
            for path in basetemp.iterdir():
                if path.name.startswith('test_genuine_producer_uses_b') and not path.is_symlink():
                    assert path.is_dir();parents(path);producer_cases.append(path)
        assert len(producer_cases)<=1
        for case in producer_cases:
            for leaf in ('NOT-A-MODEL.json','NOT-A-RUNTIME.json','learned-0.json','learned-1.json',
                         'producer/native-identity-0.json','producer/native-identity-1.json',
                         'producer/residual-worker-0/voice-activity.json','producer/residual-worker-0/job-status.json',
                         'producer/residual-worker-1/voice-activity.json','producer/residual-worker-1/job-status.json'):
                optional(case/leaf,'producer/'+leaf)
"""
replace(needle,extra+needle)
original_ast=ast.parse(old_operator); new_ast=ast.parse(operator)
functions=lambda tree:{n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,ast.FunctionDef)}
before,after=functions(original_ast),functions(new_ast)
helpers=[name for name in before if name!='main'];assert len(helpers)==10
assert all(before[name]==after[name] for name in helpers)
write(BASE/'dispatch_once.py',operator.encode())
scope={'schema':'finite-learned-producer-sixty-nine-source-proposal-v1','status':'inactive_source_only_requires_source_peers_and_fresh_runtime_admission',
       'source_archive':rawref(BASE/'SOURCE152.zip'),'source_freeze':rawref(PACKET/'SOURCE-FREEZE.json'),
       'command_manifest':rawref(PACKET/'COMMAND-MANIFEST.json'),'operator':rawref(BASE/'dispatch_once.py'),
       'previous_operator':rawref(OLD/'dispatch_once.py'),'component_proposals':freeze['component_proposals'],
       'lineage':lineage,'selected_tests':selected,'static_expected_case_count':69,'expected_cases':expected,
       'candidate_source_count':139,'candidate_test_files':9,'owned_rows':150,'canonical_external_rows':295,
       'maximum_final_renders':0,'maximum_learned_model_calls':0,'controlled_residual_calls':2,
       'limits':plan['limits'],'scope':plan['scope'],'ten_helpers_AST_exact':helpers,
       'harness_delta':'Explicit prepend import mode for unchanged bare helper import in bridge tests; five selected test files. Direct producer metadata retains only ten source-declared JSON leaves.',
       'not_included':['Unreviewed decoder normalization worker/wrapper','Separate automatic-order slice','Final CI consumer activation or canonical installation','The prior first17 selected render cases are present as source/helpers but not rerun or requalified here.'],
       'boot_id_required':plan['boot_id_required'],'boot_admission':'Copied from the independently reviewed current-boot first17 successor; root must verify it remains current before invocation, otherwise retain this packet and make a metadata-only successor.',
       'transport':{'operator_remote':SELF,'archive_remote':ARCHIVE,'candidate_root':REMOTE}}
wrapper=ROOT/'.runtime/discovery-current-pyin28-preparation/same-size-successor/root_cwd_wrapper.py'
assert rawref(wrapper)['sha256']=='b2fcd728660e596e24e2023e4a889443b1a888a4d9237b8390d3c35fb576244b'
scope['cwd_wrapper_reference']=rawref(wrapper)
scope['cwd_wrapper_remote']='/tmp/learned69-cwd-'+ATTEMPT+'.py'
op=scope['operator'];scope['root_invocation_cwd_independent']=['/workspaces/djai-engine/.venv/bin/python','-I','-B',scope['cwd_wrapper_remote'],
    '/workspaces/djai-engine/.venv/bin/python','-I','-B',SELF,'--no-jobs-asserted','--archive',ARCHIVE,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']]
write(BASE/'SOURCE-PROPOSAL.json',encoded(scope))
print(json.dumps({key:rawref(path) for key,path in {'proposal':BASE/'SOURCE-PROPOSAL.json','operator':BASE/'dispatch_once.py','archive':BASE/'SOURCE152.zip','freeze':PACKET/'SOURCE-FREEZE.json','manifest':PACKET/'COMMAND-MANIFEST.json'}.items()},indent=2))
