"""Preserved exact-path/hash guardian admission; no target imports or tests."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = ROOT / '.runtime/decoded-supervised-parent-control-preparation'
HERE = BASE / 'exact-tmp-guard-successor'
TEST = 'tests/test_decoded_supervised_parent.py'
before = (BASE / 'proposed' / TEST).read_bytes()
assert len(before) == 12063
assert hashlib.sha256(before).hexdigest() == '6252ba68fcaba50ff26dfe0ee22c110111dd5f43b29f4a930538d49e86fcb716'
old = ("    guarded = [argument for argument in parent.cmdline()\n"
       "               if Path(argument).name == 'run_guarded_check.py']\n"
       "    assert len(guarded) == 1, 'This actual-process control requires the existing guarded check parent.'\n"
       "    guard_path = Path(guarded[0])\n"
       "    if not guard_path.is_absolute():\n"
       "        guard_path = Path(parent.cwd()) / guard_path\n"
       "    guard_original = a.reference(guard_path)\n")
new = ("    guarded = []\n"
       "    for argument in parent.cmdline():\n"
       "        candidate = Path(argument)\n"
       "        if not candidate.is_absolute():\n"
       "            candidate = Path(parent.cwd()) / candidate\n"
       "        if str(candidate) in DECLARED_GUARDS:\n"
       "            guarded.append(candidate)\n"
       "    assert len(guarded) == 1, 'The actual parent must be one exact declared ROOT guard.'\n"
       "    guard_path = guarded[0]\n"
       "    guard_original = a.reference(guard_path)\n"
       "    expected_guard_bytes, expected_guard_sha256 = DECLARED_GUARDS[str(guard_path)]\n"
       "    assert (guard_original['bytes'], guard_original['sha256']) == (expected_guard_bytes, expected_guard_sha256)\n")
declaration = ("DECLARED_GUARDS = {\n"
    "    '/workspaces/djai-engine/scripts/run_guarded_check.py':\n"
    "        (5768, '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e'),\n"
    "    '/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py':\n"
    "        (5784, '3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd'),\n"
    "}\n\n\n")
text = before.decode('utf-8')
assert text.count(old) == 1
after = text.replace(old, new)
marker = "@pytest.fixture(scope='module')\n"
assert after.count(marker) == 1
after = after.replace(marker, declaration + marker)
assert after.replace(declaration, '').replace(new, old).encode('utf-8') == before
old_tree, new_tree = ast.parse(before), ast.parse(after)
for name in ('test_full_source_normalizer_uses_real_supervised_child_and_retains_original_grant', 'deepcopy_rows'):
    old_node = next(node for node in old_tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
    new_node = next(node for node in new_tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
    assert ast.dump(old_node, include_attributes=False) == ast.dump(new_node, include_attributes=False)
old_fixture = next(node for node in old_tree.body if isinstance(node, ast.FunctionDef) and node.name == 'supervised_scope')
new_fixture = next(node for node in new_tree.body if isinstance(node, ast.FunctionDef) and node.name == 'supervised_scope')
def tail(node):
    position = next(i for i, child in enumerate(node.body)
                    if isinstance(child, ast.Assign) and isinstance(child.targets[0], ast.Name)
                    and child.targets[0].id == 'parent_identity')
    return ast.dump(ast.Module(body=node.body[position:], type_ignores=[]), include_attributes=False)
assert tail(old_fixture) == tail(new_fixture)
for folder in ('originals', 'proposed', 'diffs'):
    (HERE / folder / Path(TEST).parent).mkdir(parents=True, exist_ok=True)
(HERE / 'originals' / TEST).write_bytes(before)
(HERE / 'proposed' / TEST).write_bytes(after.encode('utf-8'))
(HERE / 'diffs' / (TEST + '.patch')).write_bytes(''.join(difflib.unified_diff(text.splitlines(True), after.splitlines(True),
    fromfile='held-parent3/' + TEST, tofile='exact-tmp-guard-successor/' + TEST)).encode('utf-8'))
readme = (BASE / 'README.md').read_bytes()
(HERE / 'originals/README.md').write_bytes(readme)
(HERE / 'README.md').write_bytes(readme + (
    '\n## Exact guard admission successor\n\n'
    'This cloud-only control recognizes exactly the canonical absolute ROOT\n'
    'paths `/workspaces/djai-engine/scripts/run_guarded_check.py` (5,768 bytes;\n'
    '`065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e`)\n'
    'and `/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py` (5,784 bytes;\n'
    '`3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd`).\n'
    'It proves the selected original file bytes and physical owner before use\n'
    'and retains that owner through the unchanged live PID/birth checks. The\n'
    'TMP guard retains the same 600-second/3072-MiB/256-MiB/two-thread limits\n'
    'while placing guard outputs on the admitted TMP volume. No basename\n'
    'wildcard, unknown guardian, hash change, output-cap increase or source\n'
    'activation is accepted. All three original test methods/assertions and\n'
    'the fixture lifecycle after guard admission are unchanged.\n').encode('utf-8'))
def record(path):
    data = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
base_proposal = json.loads((BASE / 'SOURCE-PROPOSAL.json').read_bytes())
archive = HERE / 'SOURCE.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as handle:
    info = zipfile.ZipInfo(TEST, (2026, 10, 13, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o600 << 16
    handle.writestr(info, after.encode('utf-8'))
with zipfile.ZipFile(archive) as handle:
    assert handle.testzip() is None and handle.namelist() == [TEST] and handle.read(TEST) == after.encode('utf-8')
for path in (HERE / 'proposed' / TEST, HERE / 'README.md'):
    data = path.read_bytes()
    assert data.endswith(b'\n')
    assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in data.splitlines(keepends=True))
proposal = {**base_proposal,
    'schema': 'genuine-supervised-normalizer-parent-exact-tmp-guard-successor-v1',
    'base_proposal': record(BASE / 'SOURCE-PROPOSAL.json'),
    'independent_prior_source_peer': record(ROOT / '.runtime/decoded-supervised-parent-independent/SOURCE-REVIEW.json'),
    'targets': [{'target': TEST, 'before': record(BASE / 'proposed' / TEST),
                'retained_original': record(HERE / 'originals' / TEST), 'after': record(HERE / 'proposed' / TEST)}],
    'source_archive': record(archive), 'documentation': record(HERE / 'README.md'),
    'declared_guards': [
        {'path': '/workspaces/djai-engine/scripts/run_guarded_check.py', 'bytes': 5768,
         'sha256': '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e'},
        {'path': '/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py', 'bytes': 5784,
         'sha256': '3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd'}],
    'checks': base_proposal['checks'] + ['Removing only exact guard admission/declaration reproduces held12063 body.',
        'Test method/helper AST and fixture lifecycle tail unchanged;3 cases/caps identical.'],
    'unverified': ['Exact TMP guard bytes/owner require fresh operator preflight; no cloud read or test execution here.',
        'Independent successor source peer and three actual cases pending; no source activation, publicMixController, frontend/musical readiness or CI clearance.']}
(HERE / 'SOURCE-PROPOSAL.json').write_bytes(json.dumps(proposal, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
assert (BASE / 'proposed' / TEST).read_bytes() == before
assert (BASE / 'README.md').read_bytes() == readme
print(json.dumps({'proposal': record(HERE / 'SOURCE-PROPOSAL.json'), 'archive': record(archive),
                 'test': record(HERE / 'proposed' / TEST), 'documentation': record(HERE / 'README.md')}, sort_keys=True))
