"""Prepare one explicit test-policy adaptation without importing project code."""
import ast
import hashlib
import json
from pathlib import Path

root = Path.cwd()
capture_raw = (root / '.runtime/SELECTOR-INTEGRATED-PINS.json').read_bytes()
assert (len(capture_raw), hashlib.sha256(capture_raw).hexdigest()) == (79193, '863fbd21e400d3b320d2ca7d5bfcbe3872351065bd88824ecefbf3fb4ed0fda4')
capture = json.loads(capture_raw)
assert len(capture['files']) == 244
source_path = root / 'tests/test_hdemucs_admission.py'
original = source_path.read_bytes()
original_pin = {'bytes': len(original), 'sha256': hashlib.sha256(original).hexdigest()}
assert original_pin == capture['files']['tests/test_hdemucs_admission.py']
old_constant = b'STEM_MINIMUM_POLICY_SECONDS = 10.'
new_constant = b'STEM_MINIMUM_POLICY_SECONDS = 25.'
old_name = b'test_stem_declares_conservative_ten_second_admission_policy'
new_name = b'test_stem_declares_conservative_measured_admission_policy'
assert original.count(old_constant) == original.count(old_name) == 1
proposed = original.replace(old_constant, new_constant).replace(old_name, new_name)
assert proposed.replace(new_constant, old_constant).replace(new_name, old_name) == original
original_ast = ast.parse(original)
proposed_ast = ast.parse(proposed)
for node in proposed_ast.body:
    if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == 'STEM_MINIMUM_POLICY_SECONDS' for target in node.targets):
        assert isinstance(node.value, ast.Constant) and node.value.value == 25.
        node.value.value = 10.
    if isinstance(node, ast.FunctionDef) and node.name == new_name.decode():
        node.name = old_name.decode()
assert ast.dump(original_ast, include_attributes=False) == ast.dump(proposed_ast, include_attributes=False)
destination = root / '.runtime/EARNED-ADMISSION-INTEGRATION-PREPARE'
destination.mkdir(exist_ok=False)
with (destination / 'test_hdemucs_admission.py.txt').open('xb') as stream:
    stream.write(proposed)
record = {
    'status': 'prepared_not_integrated_or_executed',
    'original': original_pin,
    'proposed': {'bytes': len(proposed), 'sha256': hashlib.sha256(proposed).hexdigest()},
    'permanent_module_members': 125,
    'permanent_cases_added_or_removed': 0,
    'changes': ['STEM_MINIMUM_POLICY_SECONDS 10 to 25', 'Declaration test name replaces ten-second wording with measured-policy wording'],
    'all_function_bodies_and_decorators_unchanged': True,
    'entire_module_ast_equal_after_explicit_constant_and_name_normalization': True,
    'prerequisite': 'Actual calibration qualification, predeclared margin, reviewed staged GREEN3 and exact integration admission must all be earned before canonical mutation.'
}
raw = (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()
with (destination / 'TEST-ADAPTATION.json').open('xb') as stream:
    stream.write(raw)
assert source_path.read_bytes() == original
print(json.dumps(record, sort_keys=True))
