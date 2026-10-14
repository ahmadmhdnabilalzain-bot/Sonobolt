"""Independent root AST/byte review only; no project imports or execution."""
import ast
import hashlib
import json
from pathlib import Path

root = Path.cwd()
old_source = (root / 'src/djai/automatic_analysis.py').read_bytes()
new_source = (root / 'development/hdemucs-earned-admission-repair-candidate/automatic_analysis.py').read_bytes()
assert (len(old_source), hashlib.sha256(old_source).hexdigest()) == (43578, '32ab0aac8317959c412b7cafb253c7ff411c951f1230b31bfd5d8c1a4e82eeb9')
assert (len(new_source), hashlib.sha256(new_source).hexdigest()) == (43882, 'd1d822a0d71046917ad1361ecdf91bd22400aef7151816a80c762dbc7e2057bf')
old_ast, new_ast = ast.parse(old_source), ast.parse(new_source)
changed_keywords = 0
for node in ast.walk(new_ast):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'Branch' and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == 'stems':
        for keyword in node.keywords:
            if keyword.arg == 'minimum_startup_seconds':
                assert isinstance(keyword.value, ast.Constant) and keyword.value.value == 25.
                keyword.value.value = 10.
                changed_keywords += 1
assert changed_keywords == 1
assert ast.dump(old_ast, include_attributes=False) == ast.dump(new_ast, include_attributes=False)
functions = [node.name for node in old_ast.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
old_test = (root / 'tests/test_hdemucs_admission.py').read_bytes()
new_test = (root / '.runtime/EARNED-ADMISSION-INTEGRATION-PREPARE/test_hdemucs_admission.py.txt').read_bytes()
assert (len(old_test), hashlib.sha256(old_test).hexdigest()) == (8600, 'bec71c526c7238b096ff16cd0216d1fb969fb8cdbcba79b6ee21678ef82c73fc')
assert (len(new_test), hashlib.sha256(new_test).hexdigest()) == (8598, '0a8a8ed2c835e6cd4ed5fe3b27a7f252e62d0940b8ca355a1adb9dc4a417e0a9')
test_ast = ast.parse(new_test)
for node in test_ast.body:
    if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == 'STEM_MINIMUM_POLICY_SECONDS' for target in node.targets):
        assert node.value.value == 25.
        node.value.value = 10.
    if isinstance(node, ast.FunctionDef) and node.name == 'test_stem_declares_conservative_measured_admission_policy':
        node.name = 'test_stem_declares_conservative_ten_second_admission_policy'
assert ast.dump(ast.parse(old_test), include_attributes=False) == ast.dump(test_ast, include_attributes=False)
record = {
    'verdict': 'CLEAR_SOURCE_ONLY',
    'staged_source_bytes': 43882,
    'staged_source_sha256': hashlib.sha256(new_source).hexdigest(),
    'source_delta': 'Only stems minimum_startup_seconds 10 to 25 plus scope comments',
    'unchanged_function_class_ASTs': functions,
    'entire_source_AST_equal_after_one_declared_keyword_normalization': True,
    'test_delta': 'One matching policy constant and declaration-case name; complete AST otherwise unchanged',
    'permanent_test_cases_added_or_removed': 0,
    'project_imports': False,
    'test_or_model_execution': False,
    'canonical_changes': False,
    'required_next': 'Actual staged GREEN3 and reviewed one-use integration followed by fresh integrated source-epoch verification'
}
destination = root / '.runtime/EARNED-ADMISSION-INTEGRATION-PREPARE/ROOT-SOURCE-REVIEW.json'
with destination.open('xb') as stream:
    stream.write((json.dumps(record, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(record, sort_keys=True))
