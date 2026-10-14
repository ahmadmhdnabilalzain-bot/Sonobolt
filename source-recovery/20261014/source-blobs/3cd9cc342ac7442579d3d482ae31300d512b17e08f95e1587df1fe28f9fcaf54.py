import ast
import hashlib
import json
from pathlib import Path

root = Path(r'C:\Users\Opera\Projects\DJAI')
base = root / '.runtime/prepared-mix-render-recovery-preparation/corrected-source-successor/packet'
name = 'src/djai/prepared_set/natural_execution.py'
source_path = base / name
before = source_path.read_bytes()
old = b'from . import component_deck as D, render_set as R\n'
new = b"from . import component_deck as D\nfrom importlib import import_module\nR = import_module(__package__ + '.render_set')\n"
assert before.count(old) == 1
after = before.replace(old, new)
assert after.replace(new, old) == before
old_ast, new_ast = ast.parse(before), ast.parse(after)
definitions = lambda tree: {node.name: ast.dump(node, include_attributes=False) for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
assert definitions(old_ast) == definitions(new_ast)
folder = root / '.runtime/natural-render-module-binding-successor'
folder.mkdir(exist_ok=False)
for prefix, body in (('originals', before), ('proposed', after)):
    path = folder / prefix / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as handle:
        handle.write(body)

def proof(path):
    body = path.read_bytes()
    return {'path': path.relative_to(root).as_posix(), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}

value = {'schema': 'natural-render-module-binding-successor-v1',
    'status': 'inactive_narrow_source_repair_requires_independent_peer_and_four_real_reruns',
    'observed_failure': "Four unchanged connected cases: AttributeError: 'function' object has no attribute '_verify_assets'; seven compiled-transport mutation controls passed.",
    'repair': 'Bind the already existing renderer submodule explicitly through standard importlib.import_module; keep the public package render_set function and every class/function implementation unchanged.',
    'target': name, 'before': proof(source_path), 'retained_original': proof(folder / 'originals' / name),
    'after': proof(folder / 'proposed' / name),
    'checks': ['Exact one import-block reversal.', 'Every original function and class AST unchanged.', 'New AST parses; no target import or numerical execution.'],
    'unchanged_controls': [proof(base / path) for path in ('tests/test_natural_execution.py', 'tests/test_natural_order_connected.py', 'tests/test_natural_compiled_transport.py')],
    'next_runtime_cases': ['tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm[5]',
        'tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm[6]',
        'tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm[7]',
        'tests/test_natural_order_connected.py::test_shuffled_upload_renders_automatic_order_with_original_source_owned_carriers'],
    'new_controls_added': 0, 'maximum_renders': 4, 'optional_model_calls': 0,
    'canonical_activation': False, 'merge_clearance': False, 'engine_ready': False}
with (folder / 'SOURCE-PROPOSAL.json').open('xb') as handle:
    handle.write((json.dumps(value, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(proof(folder / 'SOURCE-PROPOSAL.json')))
