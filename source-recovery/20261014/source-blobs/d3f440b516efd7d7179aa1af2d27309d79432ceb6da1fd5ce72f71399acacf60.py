"""Final scoped verification with structured outcomes; no production readiness claim."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
repo = here.parents[1]
folder = repo / 'demo-output/right-now-cue-aligned-v6'
receipt = json.loads((folder / 'RECEIPT.json').read_text())
guard = json.loads((here / 'GUARDED-RESULT.json').read_text())
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged']
for name in ('make_cue_aligned.py', 'cue_join.py'):
    expected = next(r for r in receipt['operator_sources'] if Path(r['path']).name == name)
    assert hashlib.sha256((here / name).read_bytes()).hexdigest() == expected['sha256']
files = [here / n for n in ('cue_join.py', 'make_cue_aligned.py', 'test_cue_join.py',
    'unpack_delivery.py', 'build_waveform_view.py', 'verify_local.py')]
for file in files:
    ast.parse(file.read_text(encoding='utf-8'), filename=str(file))
for relative in ('PLAN.md', 'docs/PROGRESS.md', 'docs/DJ-REMAKE-ENERGY-POLICY.md'):
    rows = (repo / relative).read_text(encoding='utf-8-sig').splitlines()
    assert not any(row.rstrip() != row for row in rows), relative
checks = []
for command in ([sys.executable, '-B', str(here / 'test_cue_join.py')],
                [sys.executable, '-B', str(here / 'boundary-review/review_delivery_v6.py')],
                ['git', 'diff', '--check']):
    run = subprocess.run(command, cwd=repo, capture_output=True, text=True)
    checks.append({'command': command, 'exit_code': run.returncode})
    if run.returncode:
        print(run.stdout + run.stderr)
        raise SystemExit(run.returncode)
review = json.loads((here / 'boundary-review/DELIVERY-REVIEW.json').read_text())
assert review['status'] == 'pass'
result = {'status': 'pass', 'checks': checks, 'ast_files': len(files),
          'changed_document_whitespace_check': 'pass', 'guarded_render_exit_code': 0,
          'local_remote_operator_source_identity': 'pass', 'independent_saved_pcm_review': 'pass',
          'production_ready': False, 'rendered_browser_verified': False}
(here / 'CHECKS.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
