import ast
import hashlib
import json
from pathlib import Path

folder = Path('development/ci-current-selector-integration-preparation')
initial = Path('development/ci-repair-current-fixtures-candidate/test_selector_authority.py')
raw = initial.read_bytes()
value = raw.replace(b'ROOT = Path(__file__).resolve().parents[2]', b'ROOT = Path(__file__).resolve().parents[1]')
assert value != raw
before = ast.parse(raw)
after = ast.parse(value)
functions = lambda tree: {n.name: ast.dump(n, include_attributes=False) for n in tree.body
                          if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
assert functions(before) == functions(after)
assert len(functions(before)) == 3
path = folder / 'test_selector_word_authority.py'
with path.open('xb') as stream:
    stream.write(value)
compile(value, str(path), 'exec')
pin = lambda b: {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
proof = {'schema': 'permanent-selector-authority-adaptation-v1',
         'status': 'source_only_integration_not_performed', 'initial': pin(raw), 'permanent': pin(value),
         'permanent_target': 'tests/test_selector_word_authority.py',
         'exact_function_class_asts': True, 'function_count': 3, 'parametrized_cases': 4,
         'only_ast_delta': 'ROOT.parents[2] becomes ROOT.parents[1] for the permanent tests directory.',
         'canonical_subject': 'Original harness imports genuine djai.mix_job; no staged plugin in permanent use.',
         'scope': 'Controlled original detector/zero-PCM harness; no installed model or trained quality qualification.'}
with (folder / 'PERMANENT-TEST-ADAPTATION.json').open('xb') as stream:
    stream.write((json.dumps(proof, indent=2, allow_nan=False) + '\n').encode())
print(json.dumps(proof))
