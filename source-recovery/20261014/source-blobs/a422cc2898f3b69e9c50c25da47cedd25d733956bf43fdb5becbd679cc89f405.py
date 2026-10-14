"""Stdlib source/metadata inspection only. Never import or execute subjects."""
import ast
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
PREPARATION = BASE.parent
ROOT = PREPARATION.parents[1]


def reference(path):
    raw = path.read_bytes()
    return {'path': str(path.relative_to(ROOT)).replace('\\', '/'), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


def dump(node):
    return ast.dump(node, include_attributes=False)


def inspect():
    old_auto = PREPARATION/'originals/src__djai__automatic_analysis.py.txt'
    new_auto = BASE/'src/djai/automatic_analysis.py'
    old = ast.parse(old_auto.read_bytes())
    new = ast.parse(new_auto.read_bytes())
    assert new_auto.read_bytes().startswith(old_auto.read_bytes())
    assert [dump(n) for n in new.body[:len(old.body)]] == [dump(n) for n in old.body]
    deltas = {}
    for original, proposed, expected in (
        ('src__djai__mix_job.py.txt', 'src/djai/mix_job.py', ['create_mix']),
        ('development__jamalt-pyin-current116-pair-successor__driver_candidate.py.txt',
         'driver_candidate.py', ['run_pair']),
    ):
        a = ast.parse((PREPARATION/'originals'/original).read_bytes())
        b = ast.parse((BASE/proposed).read_bytes())
        funcs = lambda tree: {n.name: dump(n) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        aa, bb = funcs(a), funcs(b)
        assert set(aa) == set(bb)
        changed = [name for name in aa if aa[name] != bb[name]]
        assert changed == expected
        deltas[proposed] = changed
    tests = BASE/'tests/test_analysis_obligation_queue.py'
    parsed = ast.parse(tests.read_bytes())
    cases = [n for n in parsed.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
    assert len(cases) == 10 and all(not n.decorator_list for n in cases)
    first = ast.parse((BASE/'history/test-first-v1/test_analysis_obligation_queue.py.txt').read_bytes())
    assertions = lambda tree: [dump(n) for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    # Preserve every first-epoch assertion; proposed-only reached clock/foreign
    # ownership faults add assertions to existing Q6/Q10 without adding IDs.
    original_cases = {n.name: n for n in first.body if isinstance(n, ast.FunctionDef)}
    for case in cases:
        remaining = iter(assertions(case))
        for old_assertion in assertions(original_cases[case.name]):
            assert any(item == old_assertion for item in remaining)
    compiled = []
    for path in sorted(BASE.rglob('*.py')):
        compile(ast.parse(path.read_bytes()), str(path), 'exec')
        compiled.append(reference(path))
    baseline = json.loads((PREPARATION/'BASELINE.json').read_bytes())
    drift = [row for row in baseline['files'] if reference(ROOT/row['path']) != row]
    assert sorted(str(p.relative_to(ROOT)).replace('\\', '/') for p in (ROOT/'src/djai').rglob('*.py')) == baseline['production_members']
    assert sorted(str(p.relative_to(ROOT)).replace('\\', '/') for p in (ROOT/'tests').rglob('*.py')) == baseline['permanent_test_members']
    for row in baseline['direct_snapshots']:
        assert reference(ROOT/row['snapshot']['path']) == row['snapshot']
    return {'schema': 'natural-analysis-queue-static-check-v1', 'status': 'source_only_no_target_execution',
            'original_automatic_module_prefix_exact': True, 'original_automatic_ast_nodes': len(old.body),
            'caller_function_deltas': deltas, 'all_first_epoch_test_assertions_retained': True,
            'cases': [n.name for n in cases], 'compiled_sources': compiled,
            'baseline_drift': [{'original': r, 'current': reference(ROOT/r['path'])} for r in drift],
            'dispatch_eligible': False, 'target_imports': False, 'tests_executed': False}


if __name__ == '__main__':
    print(json.dumps(inspect(), indent=2))
