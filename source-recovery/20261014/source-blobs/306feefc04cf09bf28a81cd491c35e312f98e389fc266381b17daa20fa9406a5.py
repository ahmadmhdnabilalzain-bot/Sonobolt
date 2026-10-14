"""Source-only checks and packaging for the immutable compiled handoff repair."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = ROOT / '.runtime/prepared-mix-connected-union-preparation/packet'
HERE = ROOT / '.runtime/natural-compiled-transport-snapshot-successor'
TARGET = 'src/djai/prepared_set/__init__.py'
TEST = 'tests/test_natural_compiled_transport.py'


def record(path):
    body = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
            'sha256': hashlib.sha256(body).hexdigest()}


before = (HERE / 'originals' / TARGET).read_bytes()
assert (BASE / TARGET).read_bytes() == before
after = (HERE / 'proposed' / TARGET).read_bytes()
old = ("            supplied['map_references']=deepcopy(map_references)\n"
       "            seal(supplied); guard()\n"
       "            return execute_from_reports(request,reports,automatic_closures,folder,context,supplied,\n"
       "                guard=guard,publish=publish_original)\n")
new = ("            execution_transport = deepcopy(supplied)\n"
       "            execution_transport['map_references'] = deepcopy(map_references)\n"
       "            seal(execution_transport); guard()\n"
       "            return execute_from_reports(request,reports,automatic_closures,folder,context,execution_transport,\n"
       "                guard=guard,publish=publish_original)\n")
assert after.decode('utf-8').count(new) == 1
assert after.decode('utf-8').replace(new, old).encode('utf-8') == before
before_tree = ast.parse(before)
after_tree = ast.parse(after)
def named(tree, name):
    return next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
old_from = named(before_tree, 'from_reports')
new_from = named(after_tree, 'from_reports')
for name in ('seal', 'pure', 'guard', 'publish', 'stage'):
    old_node = next(node for node in old_from.body if isinstance(node, ast.FunctionDef) and node.name == name)
    new_node = next(node for node in new_from.body if isinstance(node, ast.FunctionDef) and node.name == name)
    assert ast.dump(old_node, include_attributes=False) == ast.dump(new_node, include_attributes=False)
unchanged = [record(BASE / name) for name in (
    'src/djai/prepared_set/natural_contract.py', 'src/djai/prepared_set/natural_execution.py',
    'src/djai/prepared_set/authority.py', 'src/djai/prepared_set/intro_contract.py',
    'tests/test_natural_execution.py', 'tests/test_natural_order_connected.py', 'tests/controlled_sources.py')]
for name in (TARGET, TEST):
    body = (HERE / 'proposed' / name).read_bytes()
    ast.parse(body, filename=name)
    assert body.endswith(b'\n')
    assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in body.splitlines(keepends=True))
conditions = ('unchanged_handoff', 'compiled_mutated', 'transport_mutated',
              'saved_map_owner_replaced', 'report_mutated', 'context_mutated', 'source_owner_replaced')
test_tree = ast.parse((HERE / 'proposed' / TEST).read_bytes())
test_node = named(test_tree, 'test_reached_natural_transport_preserves_compiled_authority_and_rejects_mutation')
assert len(test_node.decorator_list) == 1
assert ast.literal_eval(test_node.decorator_list[0].args[1]) == conditions
ids = [TEST + '::' + test_node.name + '[' + condition + ']' for condition in conditions]
archive = HERE / 'SOURCE.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as handle:
    for name in (TARGET, TEST):
        info = zipfile.ZipInfo(name, (2026, 10, 13, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o600 << 16
        handle.writestr(info, (HERE / 'proposed' / name).read_bytes())
with zipfile.ZipFile(archive) as handle:
    assert handle.testzip() is None
    assert handle.namelist() == [TARGET, TEST]
    for name in handle.namelist():
        assert handle.read(name) == (HERE / 'proposed' / name).read_bytes()
proposal = {'schema': 'natural-compiled-transport-snapshot-source-successor-v1',
    'canonical_mutations': False, 'target_imports_or_execution': False,
    'observed_failure': 'Actual110:106PASS4FAIL. All four unchanged render controls failed after original tuple/list repair at Original prepared-set semantic authority changed.',
    'repair': 'Preserve the already-sealed compiled object. Deepcopy a separate execution transport, attach the original map references to that fresh transport, seal it and run the unchanged guard before handoff.',
    'targets': [
        {'target': TARGET, 'before': record(BASE / TARGET), 'retained_original': record(HERE / 'originals' / TARGET), 'after': record(HERE / 'proposed' / TARGET)},
        {'target': TEST, 'before': None, 'after': record(HERE / 'proposed' / TEST)}],
    'source_archive': record(archive), 'unchanged_original_source_and_controls': unchanged,
    'prospective_control_ids': ids, 'prospective_cases': len(ids),
    'new_controls': 'Real from_reports input/code/source/map-owner checks and semantic seals, with explicit fake report validation, closure, producer, compiler and terminal execution for the bookkeeping boundary. One unchanged handoff and six reached mutation refusals; no musical claims.',
    'unchanged_render_controls_required': [
        'tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm[5]',
        'tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm[6]',
        'tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm[7]',
        'tests/test_natural_order_connected.py::test_shuffled_upload_renders_automatic_order_with_original_source_owned_carriers'],
    'checks': ['Exact repair reversal reproduces original110 source.',
               'seal/pure/guard/publish/stage nested function ASTs unchanged.',
               'Both Python bodies AST parse; source whitespace clean.',
               'Seven unique literal prospective cases; ZIP CRC, member names and bodies exact.'],
    'maximum_new_control_final_renders': 0, 'optional_model_calls': 0,
    'unverified': ['Independent peer review and all runtime controls/reruns pending.',
                   'No activation, CI, customer musical calibration, readiness or merge clearance.']}
path = HERE / 'SOURCE-PROPOSAL.json'
path.write_bytes(json.dumps(proposal, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
print(json.dumps({'proposal': record(path), 'archive': record(archive),
                  'targets': proposal['targets'], 'cases': len(ids)}, sort_keys=True))
