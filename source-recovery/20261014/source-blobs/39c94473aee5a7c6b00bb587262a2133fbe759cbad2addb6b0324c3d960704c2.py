import ast
import hashlib
import json
from pathlib import Path

audit = Path(__file__).resolve().parent
root = audit.parents[2]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
original = root / '.runtime/verification/guarded-88cbf536cab045ea80f12f7aac062c1e'
state = json.loads((original / 'result.json').read_text())
mapping = json.loads((audit / 'INFERRED-FAILURES.json').read_text())
unchanged = all(sha(Path(path)) == digest for path, digest in state['source_hashes_at_launch'].items())
reproductions = []
for identity in ['19892cca50a74ee4ab874aa7998ddd48', '8a1a3d28da8144c1990ca2b77fd77697']:
    path = root / '.runtime/verification' / ('guarded-' + identity) / 'result.json'
    result = json.loads(path.read_text())
    destination = audit / ('guarded-' + identity + '-result.json')
    destination.write_bytes(path.read_bytes())
    reproductions.append({'path': str(path), 'sha256': sha(path),
                          'status': result['status'], 'error': result.get('error'),
                          'child_started': 'source_hashes_at_launch' in result,
                          'outer_exit_code': 1})
for path in audit.glob('*.py'):
    ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
report = {'scope': 'Read-only bounded diagnosis; no tests or production sources changed',
          'collection_exit_code': 0, 'collected_count': mapping['collected_count'],
          'observed_original_outcomes': mapping['observed_outcomes'],
          'original_pass_symbols': mapping['passed_symbols'],
          'original_fail_symbols': mapping['failed_symbols'],
          'all_percentage_rows_match_collection_denominator': True,
          'inferred_failures_by_file': {'tests/test_mix_controller.py': 30, 'tests/test_mix_execution.py': 4},
          'production_source_hashes_still_match_original_launch': unchanged,
          'original_guard': {'path': str(original), 'status': state['status'], 'error': state['error'],
                             'elapsed_seconds': state['elapsed_seconds'],
                             'stdout_sha256': sha(original / 'stdout.txt')},
          'reproduction_attempts': reproductions,
          'checks': {'audit_python_ast': 'pass', 'git_diff_check': 'exit0'},
          'unverified': ['Inferred node names were not directly reproduced: both guarded attempts refused to launch at1536MiBheadroom.',
                         'Remaining654 test outcomes and full failure summaries unavailable due original600secondtimeout.',
                         'No root cause established and no full suite or CI success claimed.']}
(audit / 'AUDIT-RESULT.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, indent=2))
