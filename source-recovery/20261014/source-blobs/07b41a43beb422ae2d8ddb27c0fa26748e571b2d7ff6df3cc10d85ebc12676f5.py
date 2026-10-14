"""Source/stdlib-only independent review; never imports reviewed subjects."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat

ROOT = Path('C:/Users/Opera/Projects/DJAI')
CANDIDATE = ROOT/'.runtime/prepared-entry-public-integration-successor'
OLD356 = ROOT/'.runtime/frozen-unexecuted-prepared-public-package-v3'
OLD348 = ROOT/'.runtime/frozen-unexecuted-prepared-public-package-v1'
HERE = ROOT/'.runtime/prepared-entry-public-integration-audio-review'
held = {}

def stamp(path):
    s = path.lstat()
    assert path.resolve(strict=True) == path and stat.S_ISREG(s.st_mode) and s.st_nlink == 1, path
    parents = []
    for p in path.parents:
        q = p.lstat()
        assert p.resolve(strict=True) == p and stat.S_ISDIR(q.st_mode), p
        parents.append((str(p), q.st_dev, q.st_ino, q.st_mode))
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))

def read(path):
    if path in held:
        return held[path][0]
    first = stamp(path)
    with path.open('rb') as f:
        s = os.fstat(f.fileno())
        fd = (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        assert fd[:6] == first[:6]
        raw = f.read()
        s = os.fstat(f.fileno())
        assert (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns) == fd
    assert stamp(path) == first and len(raw) == first[4]
    held[path] = (raw, first)
    return raw

def ref(path):
    raw = read(path)
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def literal(path, row):
    raw = read(path)
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == (row['bytes'],row['sha256']), path
    return raw

def tree(raw):
    return ast.parse(raw.decode('utf-8-sig'))

def functions(raw):
    out = {}
    def walk(body, prefix=''):
        for node in body:
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                out[prefix+node.name] = ast.dump(node,include_attributes=False)
            elif isinstance(node,ast.ClassDef):
                walk(node.body,prefix+node.name+'.')
    walk(tree(raw).body)
    return out

def freeze(directory, expected):
    raw = literal(directory/'SOURCE-FREEZE.json', expected)
    f = json.loads(raw)
    rows = f['owned_files']+f['external_files']
    assert len(rows) == f['row_count'] == 356
    assert len({r['path'] for r in rows}) == 356
    for r in f['owned_files']: literal(directory/r['candidate_path'],r)
    for r in f['external_files']: literal(ROOT/r['path'],r)
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) == f['production_members']
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')) == f['permanent_test_members']
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'scripts').rglob('*.py')) == f['script_members']
    assert len(f['production_members']) == 116 and len(f['permanent_test_members']) == 126
    own_python = sorted(p.relative_to(directory).as_posix() for p in directory.rglob('*.py'))
    assert own_python == sorted(r['candidate_path'] for r in f['owned_files'] if r['candidate_path'].endswith('.py'))
    return f

before = freeze(OLD356, {'bytes':103451,'sha256':'78bbd3b5ad71ca9defea029d1e09624aa418e344af33f648ea072b899de24fef'})
after = freeze(CANDIDATE, {'bytes':104190,'sha256':'38012486ac6eb8efbffc52ed2eeb334424691acd3d9958e7cd6025c597205419'})
assert before['external_files'] == after['external_files']
old_test = read(OLD356/'tests/test_prepared_public_route.py')
new_test = read(CANDIDATE/'tests/test_prepared_public_route.py')
old_line = b"for dep in ('audio','cache','performance_contract','pyin_frontend'):"
new_line = b"for dep in ('audio','cache','performance_contract','pyin_frontend','automatic_analysis'):"
assert old_test.count(old_line) == 1 and new_test.replace(new_line,old_line) == old_test
of,nf = functions(old_test),functions(new_test)
assert [k for k in of if of[k] != nf[k]] == ['inventory_subjects']
tests = [k for k in nf if k.startswith('test_')]
assert len(tests) == 7 and all(of[k] == nf[k] for k in tests)
old_product = functions(read(OLD348/'tests/test_prepared_public_route.py'))
products = [k for k in old_product if k.startswith('test_')]
assert len(products) == 4 and all(old_product[k] == nf[k] for k in products)
proposed = sorted((CANDIDATE/'proposed/src/djai').rglob('*.py'))
assert len(proposed) == 16 and len(list((CANDIDATE/'proposed/src/djai/prepared_set').glob('*.py'))) == 12
for p in proposed: assert read(p) == read(OLD356/p.relative_to(CANDIDATE))
for row in after['owned_files']:
    name = row['candidate_path']
    if name != 'tests/test_prepared_public_route.py': assert read(CANDIDATE/name) == read(OLD356/name), name

delta = json.loads(read(CANDIDATE/'INVENTORY-DELTA.json'))
changed = {}
for d in delta['source_changes']:
    original = literal(ROOT/d['preserved_before']['path'], d['preserved_before'])
    assert literal(ROOT/d['canonical_before']['path'],d['canonical_before']) == original
    revised = literal(ROOT/d['proposed_after']['path'],d['proposed_after'])
    a,b = functions(original),functions(revised)
    names = sorted(k for k in a.keys()|b.keys() if a.get(k) != b.get(k))
    assert names == sorted(d['changed_or_added_functions'])
    changed[d['canonical_before']['path']] = names
    observed = ''.join(difflib.unified_diff(original.decode().replace('\r\n','\n').splitlines(True),revised.decode().replace('\r\n','\n').splitlines(True),fromfile=d['canonical_before']['path'],tofile=d['proposed_after']['path']))
    assert observed == d['diff']
for d in json.loads(read(CANDIDATE/'SOURCE-DELTA.json'))['copies']:
    original = literal(ROOT/d['before']['path'],d['before'])
    assert original == literal(ROOT/d['preserved']['path'],d['preserved'])
    revised = literal(ROOT/d['proposed']['path'],d['proposed'])
    # Actual declaration/diffs are retained; parsing is not target execution.
    tree(original); tree(revised)
helper = delta['unchanged_original_helper']
assert literal(ROOT/helper['canonical']['path'],helper['canonical']) == literal(ROOT/helper['preserved']['path'],helper['preserved'])

manifest = json.loads(read(CANDIDATE/'COMMAND-MANIFEST.json'))
assert [r['name'] for r in manifest['expected_cases']] == tests
assert all(r['classname']=='tests.test_prepared_public_route' for r in manifest['expected_cases'])
assert manifest['expected_count']==7 and manifest['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['guard_argv'][6:]==manifest['child_argv']
assert manifest['maximum_create_mix_calls']==3 and manifest['positive_renders']==2 and manifest['one_shared_context_seconds']==600
assert read(CANDIDATE/'pytest.ini') == b'[pytest]\n'
for p in proposed+[CANDIDATE/'tests/test_prepared_public_route.py',CANDIDATE/'tests/controlled_sources.py']:
    compile(tree(read(p)),str(p),'exec')
prospective = after['prospective_production_files']
assert len(prospective)==128 and len(after['prospective_production_members'])==128
# All advertised projected source bytes are exactly active or proposed source.
mapping={r.get('logical_path',r['path']):r for r in prospective}
assert set(mapping)==set(after['prospective_production_members'])
for name,row in mapping.items():
    private=CANDIDATE/'proposed'/name
    actual=private if private.is_file() else ROOT/name
    assert actual == ROOT/row['path']
    literal(actual,row)

for p,(raw,s) in held.items():
    assert stamp(p)==s
    with p.open('rb') as f:
        q=os.fstat(f.fileno());assert (q.st_dev,q.st_ino,q.st_mode,q.st_nlink,q.st_size,q.st_mtime_ns)==s[:6]
        assert f.read()==raw
        q=os.fstat(f.fileno());assert (q.st_dev,q.st_ino,q.st_mode,q.st_nlink,q.st_size,q.st_mtime_ns)==s[:6]
    assert stamp(p)==s
receipt={
 'schema':'prepared-public-integration-independent-source-review-v1',
 'status':'source_setup_clear_for_seven_prospective_controls_only',
 'source_references':{'predecessor356':ref(OLD356/'SOURCE-FREEZE.json'),'successor356':ref(CANDIDATE/'SOURCE-FREEZE.json'),'inventory_delta':ref(CANDIDATE/'INVENTORY-DELTA.json'),'tests':ref(CANDIDATE/'tests/test_prepared_public_route.py'),'command':ref(CANDIDATE/'COMMAND-MANIFEST.json')},
 'static_checks':{'rows_per_freeze':356,'owned_rows':42,'external_rows':314,'all_literal_rows_before_after':True,'held_unique_local_files':len(held),'canonical_sources':116,'canonical_permanent_tests':126,'future_sources':128,'new_package_leaves':12,'proposed_modules':16,'old_four_product_test_asts_unchanged':True,'all_seven_test_asts_unchanged_by_alias_fix':True,'sole_alias_fixture_ast_change':'inventory_subjects','original_source_delta_functions':changed,'exact_seven_manifest_ids':manifest['expected_cases'],'compile_only_files':18},
 'finding':{'id':'P1','severity':'setup_blocker_closed_in_unexecuted_successor','before':'Private G3 ExecutionContext.from_launch imported .automatic_analysis from a private package with no such leaf or alias, before intended fault injection.','repair':'Only inventory_subjects adds the genuine canonical automatic_analysis alias. Whole-buffer reverse reconstructs original27340 bytes; all seven complete test ASTs and all16 proposed modules unchanged.','historical_packet_preserved':str(OLD356.relative_to(ROOT)).replace('\\','/')},
 'source_assessment':[
  'Controller recursively captures source membership, stores source-relative archive names (root and package __init__.py remain distinct), retains immutable original records and rechecks them before Popen, terminal publication and public return.',
  'Worker recursively includes package leaves and retains original installed-source-reader records. Genuine supervision remains; original membership and records are checked after observers and final clock. The original helper and installed-source allowlist are unchanged.',
  'ExecutionContext recursively checks source/archive originals again after its final clock callback. G1/G2/G3 each inject same-byte owner replacement, byte mutation and late source membership. Controlled Popen/header/process observations are software scope only.',
  'Four retained product controls exercise genuine create_mix with proposed mix_job/prepared_set, existing canonical dependencies and composed observation evidence. They check every prepared source including unused first, 8 and4 complete shared-bar endpoints, distinct components and final bass-gain observations, later vocals and unknown-tail refusal.',
  'One600-second context covers at most three create_mix calls/two75-second positive renders plus one unknown-tail request. Original memory/floor/launch caps and CPU2 declarations are retained.'
 ],
 'remaining_limits':[
  'No target import, numerical execution, PCM read, cloud call, canonical mutation, test pass or timing result occurred in this review.',
  'Four product tests deliberately do not install proposed controller/jobs/ExecutionContext on the genuine public child path. Three new guard tests exercise those proposed bodies separately with controlled process observations. An actual connected controller/worker run remains required for that integration claim.',
  'Default observe_entry_evidence returns unsupported with natural meter/downbeat/full-bar, aligned accompaniment, residual voice, dry vocal occupancy and full wet-tail evidence missing. Existing technical natural behavior continues with this unknown policy record; caller flags cannot qualify natural prepared output.',
  'Prepared qualification/status contracts remain TEST-only. No natural or artistic acceptance, production activation, 5/6/7-bar coverage, or measured wet-effect tail behavior is earned.'
 ],
 'source_only':True,'canonical_mutations':False,'numerical_execution':False,'production_activation':False}
HERE.mkdir(exist_ok=True)
out=HERE/'SOURCE356-ALIAS-SUCCESSOR-REVIEW.json'
raw=(json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode()
with out.open('xb') as f:f.write(raw)
assert out.read_bytes()==raw
print(json.dumps({'path':out.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'status':receipt['status']}))
