"""Prepare inactive test fixtures only; stdlib source/metadata operations."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = Path(__file__).resolve().parent
FILES = ['tests/test_analysis_obligation_queue.py', 'tests/test_mix_execution.py',
         'tests/test_mix_automatic_job.py', 'development/technique-integration-candidate/harness.py']


def ref(path):
    raw = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
    assert path.read_bytes() == raw


def observer(indent='    '):
    return '\n'.join(indent+s for s in [
        '# Internal technical compatibility fixture: exercise existing planner,',
        '# renderer and provenance oracles. The production default and the',
        '# genuine public refusal regression are not patched by this fixture.',
        'from djai import prepared_set',
        "monkeypatch.setattr(prepared_set, 'observe_entry_evidence', lambda request, reports, folder: {",
        "    'schema': 'prepared-entry-policy-observation-v1', 'status': 'unsupported',",
        "    'purpose': 'internal_technical_compatibility_fixture',",
        "    'reason': 'No prepared policy supplied by this controlled technical fixture.',",
        "    'natural_acceptance': False, 'production_activation': False})",
        '# No required-policy refusal flag is supplied. This is the separately',
        '# covered absent-flag fallback contract, not a natural qualification.',
    ])+'\n'


changes = []
for name in FILES:
    original = (ROOT/name).read_bytes()
    text = original.decode('utf-8')
    assert '\r' not in text
    proposed = text
    if name.endswith('test_analysis_obligation_queue.py'):
        proposed = proposed.replace('The original source-only release and root guard bind the exact116/126 epoch;\nthis fixture retains original current files before imports and reproves them.',
            'The launch manifest binds the complete source/test epoch. This fixture\nretains every recursive current member before imports and reproves membership\nand original owners/bytes afterward; file additions do not reset that epoch.')
        old = '    assert len(source_members) == 116 and len(test_members) == 126\n'
        assert proposed.count(old) == 1
        proposed = proposed.replace(old,
            "    assert {'src/djai/__init__.py', 'src/djai/automatic_analysis.py',\n"
            "            'src/djai/mix_job.py'} <= set(source_members)\n"
            "    assert 'tests/test_analysis_obligation_queue.py' in test_members\n")
        anchor = '    try:\n        yield SimpleNamespace(module=module, mode=mode, caller=caller, monkeypatch=monkeypatch)'
        assert proposed.count(anchor) == 1
        proposed = proposed.replace(anchor, observer()+anchor)
    elif name.endswith('test_mix_execution.py'):
        old = "    inventory = tmp_path/'inventory.py'; inventory.write_text('# stable identity\\n', encoding='utf-8')\n    monkeypatch.setattr(module, '_source_inventory', lambda: [inventory])\n"
        assert proposed.count(old) == 1
        proposed = proposed.replace(old,
            "    # Archive the genuine recursive package inventory. An invented file\n"
            "    # outside src/djai cannot exercise its relative archive contract.\n"
            "    package = module.ROOT/'src'/'djai'\n"
            "    inventory = sorted(package.rglob('*.py'), key=lambda p: p.relative_to(package).as_posix())\n"
            "    assert inventory and module._source_inventory() == inventory\n"
            "    original_sources = {path: path.read_bytes() for path in inventory}\n")
        anchor = '    return module, controller, paths, launches[0]\n'
        assert proposed.count(anchor) == 1
        proposed = proposed.replace(anchor,
            "    recorded = controller.snapshot()['implementation']['source_inventory']\n"
            "    assert [row['path'] for row in recorded] == [str(path) for path in inventory]\n"
            "    for row, path in zip(recorded, inventory):\n"
            "        relative = path.relative_to(package).as_posix()\n"
            "        assert row['name'] == relative\n"
            "        assert Path(row['archive_path']) == controller.folder/'frozen-source'/relative\n"
            "        assert path.read_bytes() == Path(row['archive_path']).read_bytes() == original_sources[path]\n"+anchor)
    elif name.endswith('test_mix_automatic_job.py'):
        anchor = 'def automatic_boundary(monkeypatch):\n    module, calls = setup_job(monkeypatch)\n'
        assert proposed.count(anchor) == 1
        proposed = proposed.replace(anchor, anchor+observer())
    else:
        anchor = "def make_case(tmp_path, monkeypatch, *, profile='scratch', count=2, real_renderer=False):\n"
        assert proposed.count(anchor) == 1
        proposed = proposed.replace(anchor, anchor+observer())
    assert proposed != text
    before_ast, after_ast = ast.parse(text), ast.parse(proposed)
    tests = lambda tree: {n.name: ast.dump(n, include_attributes=False) for n in ast.walk(tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')}
    assert tests(before_ast) == tests(after_ast)
    before_funcs = {n.name: ast.dump(n, include_attributes=False) for n in before_ast.body if isinstance(n, ast.FunctionDef)}
    after_funcs = {n.name: ast.dump(n, include_attributes=False) for n in after_ast.body if isinstance(n, ast.FunctionDef)}
    changed_functions = [key for key in before_funcs if before_funcs[key] != after_funcs[key]]
    expected = {'test_analysis_obligation_queue.py':['subject'], 'test_mix_execution.py':['captured_controller_launch'],
                'test_mix_automatic_job.py':['automatic_boundary'], 'harness.py':['make_case']}[Path(name).name]
    assert changed_functions == expected
    frozen = HERE/'original'/name
    target = HERE/'proposed'/name
    write(frozen, original)
    write(target, proposed.encode())
    patch = ''.join(difflib.unified_diff(text.splitlines(True), proposed.splitlines(True),
                    fromfile='a/'+name, tofile='b/'+name))
    patchpath = HERE/(Path(name).name+'.patch')
    write(patchpath, patch.encode())
    changes.append({'target':name, 'before':ref(ROOT/name), 'frozen_original':ref(frozen),
                    'proposed':ref(target), 'patch':ref(patchpath),
                    'changed_fixture_functions':changed_functions,
                    'all_original_test_function_asts_unchanged':True,
                    'all_other_top_level_function_asts_unchanged':True})

capture = ROOT/'.runtime/canonical128-full-regression-stream-actual-6d742fe2d9f04bb89aeb8c1eb2b7b40d/ORIGINAL-METADATA.zip'
assert ref(capture)['sha256'] == '7a9539a9194e36c8b8a68befb7e25c8afbb89e6fc78cc272f0b650ced650efee'
with zipfile.ZipFile(capture) as z:
    assert len(z.namelist()) == len(set(z.namelist())) == 23 and z.testzip() is None
    xml = z.read('tests.xml')
    cases = ET.fromstring(xml).findall('.//testcase')
    nonpasses = []
    for case in cases:
        finding = case.find('failure')
        if finding is None:
            finding = case.find('error')
        if finding is not None:
            name, cls = case.attrib['name'], case.attrib['classname']
            kind = ('recursive_inventory_setup' if cls.endswith('test_analysis_obligation_queue') else
                    'package_archive_fixture_setup' if cls.endswith('test_mix_execution') else
                    'technical_route_preempted_by_required_policy')
            nonpasses.append({'classname':cls, 'name':name, 'outcome':finding.tag, 'group':kind})
    assert len(cases) == 1635 and len(nonpasses) == 36
    assert sum(n['group']=='recursive_inventory_setup' for n in nonpasses) == 10
    assert sum(n['group']=='package_archive_fixture_setup' for n in nonpasses) == 4
    assert sum(n['group']=='technical_route_preempted_by_required_policy' for n in nonpasses) == 22

proposal = {
 'schema':'canonical128-controlled-fixture-migration-source-v1',
 'status':'inactive_source_only_requires_independent_peer_and_actual_regression',
 'original_failed_archive_reference':ref(capture),
 'original_xml_reference':{'archive_member':'tests.xml','bytes':len(xml),'sha256':hashlib.sha256(xml).hexdigest()},
 'literal_original_counts':{'tests':1635,'passed':1594,'failures':26,'errors':10,'skipped':5},
 'attribution':'Author source diagnosis only; independent actual qualification belongs to audio_features.',
 'changes':changes,
 'why':[
  'Queue fixture protects full recursive current membership, original FD/path/parent identity and bytes; exact epoch remains enforced by launch manifest. Removing obsolete116/126 counts does not skip any member or alter any ten case assertion.',
  'Launch fixture uses genuine recursive package files and checks every relative archive/body. No production path validator is widened and Popen remains the original deliberate boundary stop.',
  'Three already controlled technical fixtures provide unsupported without the optional required-policy flag, exercising the existing absent-flag fallback. The original analysis, planner, selector, renderer, deadline, publication and corruption assertions are retained.',
  'automatic_boundary is reused by compact metadata and context parent tests, so those test files remain byte exact. Queue q9 would otherwise expose a further ordinary-planner expectation after setup is repaired.',
  'No fixture supplies natural evidence, complete_TEST_set, a qualified profile, or a caller policy switch. Genuine public default refusal control is unchanged and does not consume these fixture functions.'
 ],
 'route_mapping':{
  'tests.test_mix_automatic_job':'automatic_boundary:9 failed cases retain original budget/allowance,4 late mutation and final callback oracles',
  'tests.test_compact_analysis':'_core_publication consumes automatic_boundary:4 original cap,copy and late byte rejection oracles',
  'tests.test_mix_controller':'context_core_worker consumes automatic_boundary:5 original publication and map/planning terminal mutation oracles; substituted Popen scope remains explicit',
  'tests.test_selector_word_authority':'preserved make_case controlled observer:4 original selector forgery/planner observation/full publication oracles',
  'tests.test_analysis_obligation_queue::test_q9_genuine_create_mix_retains_both_closures_before_planning':'subject controlled observer:original both closures,14 worker stubs,one pair and one planner assertion retained'
 },
 'original_nonpasses':nonpasses,
 'scope_limits':[
  'No production or canonical files edited; no tests executed or target modules imported.',
  'No failure, xfail, skip or assertion removal; all original test case ASTs are exact.',
  'No new numerical pass inferred. Full1635 actual outcomes must be observed again; these fixes may expose later genuine failures.',
  'Technical compatibility passes cannot qualify the default customer-positive route; natural positive evidence/renderer contract remain missing.'
 ]
}
write(HERE/'SOURCE-PROPOSAL.json', (json.dumps(proposal, indent=2, sort_keys=True)+'\n').encode())
for row in changes:
    assert ref(ROOT/row['target']) == row['before']
print(json.dumps({'proposal':ref(HERE/'SOURCE-PROPOSAL.json'),'targets':len(changes),'test_bodies_unchanged':True}))
