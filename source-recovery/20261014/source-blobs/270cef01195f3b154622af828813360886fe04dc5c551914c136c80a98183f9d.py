"""Independent root source review: stdlib/AST only; no target execution."""
from pathlib import Path
import ast
import hashlib
import json
import os
import stat

root = Path(r'C:\Users\Opera\Projects\DJAI')
held = {}
def read(path, pin=None):
    path = root / path
    before = path.stat()
    physical = lambda s: (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and not path.is_symlink()
    raw = path.read_bytes()
    assert physical(path.stat()) == physical(before)
    if pin is not None:
        assert (len(raw),hashlib.sha256(raw).hexdigest()) == pin
    if path in held:
        assert held[path] == (raw,physical(before))
    held[path] = raw,physical(before)
    return raw
def row(value):
    return read(value['path'],(value['bytes'],value['sha256']))
base = '.runtime/ci-current126-final-installation-preparation/'
operator = read(base+'install_ci126_once.py',(16760,'29ab9da9a5febcd53819f2efbc309407e6faf3073f8ba8c40788a7e651f82fda'))
predecessor = read('.runtime/ci-current116-fixture-repair-installation-preparation/install_fixture_admissions_once.py')
def funcs(raw):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
current,old = funcs(operator),funcs(predecessor)
helpers = ['require','encoded','identity','fields','ancestry','hold','relative','decode','row_shape','reprove','owned_write','remove_owned']
assert all(current[n] == old[n] for n in helpers)
plan = json.loads(read(base+'INSTALLATION-MANIFEST.json',(26028,'46f7dbbcb2bfc45d510c28559b847e398e4e33930d16a772ab639526dc150dc4')))
proposal = json.loads(row(plan['source_proposal']))
assert len(proposal['targets']) == 30 and len(plan['entries']) == 27
entries = {e['target']:e for e in plan['entries']}
strict = {e['path']:e for e in plan['already_installed_strict_setup']}
targets = {e['target']:e for e in proposal['targets']}
assert len(entries) == 27 and len(strict) == 3 and set(entries).isdisjoint(strict)
assert set(entries) | set(strict) == set(targets)
for name,e in targets.items():
    proposed = row(e['source'])
    if name.endswith('.py'):
        ast.parse(proposed,filename=name)
    if name in entries:
        v = entries[name]
        assert v['before'] == e['before'] and v['proposed_body'] == e['source']
        assert v['after'] == dict(e['source'],path=name)
        assert name.startswith(('development/','.github/workflows/'))
        row(v['before'])
    else:
        assert strict[name] == dict(e['source'],path=name)
        row(strict[name])
epoch = json.loads(row(plan['canonical_epoch_reference']))
assert len(epoch['rows']) == 296 and epoch['counts'] == {'source':116,'permanent_tests':126,'scripts':53,'pyproject':1}
for v in epoch['rows']:
    row(v)
manifest = json.loads(row(plan['current_publication_manifest_reference']))
assert len(manifest['current_closure']) == 523 and len(manifest['code_files']) == 326 and len(manifest['test_files']) == 126
assert len({v['path'] for v in manifest['current_closure']}) == 523
for v in manifest['current_closure']:
    if v['path'] in entries:
        assert v == entries[v['path']]['after']
    else:
        row(v)
for path,(raw,physical) in held.items():
    s = path.stat()
    assert raw == path.read_bytes() and physical == (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
result = {'schema':'ci-current126-final27-root-independent-source-review-v1',
    'status':'CLEAR_installer_source_only_whole_CI_proposal_peer_separate',
    'operator':{'path':base+'install_ci126_once.py','bytes':len(operator),'sha256':hashlib.sha256(operator).hexdigest()},
    'checks':{'inherited_helper_ASTs_exact':12,'targets':27,'external_strict_targets':3,'current_closure':523,'code_files':326,'canonical_epoch':296,'all_projected_rows_bound':True},
    'inspected_main':'Caller-pinned strict3 receipt and original published owners; all30 literal proposed bodies; canonical296 and complete523 before projections; all27 backups/stages before writes; last original predecessor reproof before serialized replace; final full authority/owner/footer reproof; no rollback of completed replacements or foreign leaves.',
    'limitations':['Serialized replace is not kernel compare-and-swap. Whole CI semantic DAG requires its separate independent source review. No test, CI, integration or merge credit.'],
    'claims':{'execution':False,'tests':False,'CI':False,'merge':False},'findings':[]}
target = root/base/'ROOT-SOURCE-REVIEW.json'
with target.open('xb') as out:
    out.write((json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
raw = target.read_bytes()
print(json.dumps({'path':target.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}))
