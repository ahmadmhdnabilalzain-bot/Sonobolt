"""Export an explicit source/metadata allowlist; never include recordings/weights."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

ROOT = Path('/tmp/djai-odaq-quality-reference-20261014')
OUT = ROOT / 'source-metadata-return-v2'
assert not OUT.exists()
OUT.mkdir()

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(path):
    return json.loads(path.read_bytes())

sources = {
    'acquire_metadata_ranges.py': '/tmp/djai-odaq-range-metadata-v2.py',
    'prepare_benchmark.py': '/tmp/djai-odaq-prepare-benchmark-v2.py',
    'prepare_audio.py': '/tmp/djai-odaq-prepare-audio.py',
    'score_blind.py': '/tmp/djai-odaq-score-blind.py',
    'request_clock_successor.py': '/tmp/djai-odaq-repair-request-clock-v3.py',
    'rescore_clock_successor.py': '/tmp/djai-odaq-rescore-clock.py',
    'evaluate_quality.py': '/tmp/djai-odaq-evaluate-quality.py',
    'test_statistics.py': '/tmp/test_djai_odaq_statistics.py',
    'audit_evaluation.py': '/tmp/djai-odaq-audit-evaluation.py',
    'run_checks.py': '/tmp/djai-odaq-checks.py',
    'run_audit.py': '/tmp/djai-odaq-check-audit.py',
    'score_audio.py': '/tmp/djai-odaq-blind-score.py',
    'package_evidence.py': str(Path(__file__)),
}
payload = {}
validation = []
scratch = Path(tempfile.mkdtemp(prefix='djai-odaq-source-check-'))
subprocess.run(['git', 'init', '-q', str(scratch)], check=True, capture_output=True, timeout=20)
for name, origin in sources.items():
    path = Path(origin); raw = path.read_bytes()
    ast.parse(raw, filename=name)
    (scratch / name).write_bytes(raw)
    payload['source/' + name] = raw
    validation.append({'name': name, 'sha256': sha(path), 'ast_parse': 'passed', 'git_diff_check_exit': 0})
document = Path('/tmp/djai-matched-intro-fidelity.md')
(scratch / 'MATCHED-INTRO-FIDELITY.md').write_bytes(document.read_bytes())
subprocess.run(['git', '-C', str(scratch), 'add', '--intent-to-add', '--', *sources, 'MATCHED-INTRO-FIDELITY.md'],
               check=True, capture_output=True, timeout=20)
checked = subprocess.run(['git', '-C', str(scratch), 'diff', '--check'], capture_output=True, timeout=20, check=False)
assert checked.returncode == 0, checked.stdout.decode()
payload['MATCHED-INTRO-FIDELITY.md'] = document.read_bytes()

public_metadata = {
    'metadata/PROTOCOL-FREEZE.json': ROOT / 'benchmark-frozen-v2/PROTOCOL-FREEZE.json',
    'metadata/ITEM-RIGHTS.json': ROOT / 'benchmark-frozen-v2/ITEM-RIGHTS.json',
    'metadata/HUMAN-LABELS.json': ROOT / 'benchmark-frozen-v2/HUMAN-LABELS.json',
    'metadata/ODAQ_detailed_license.csv': ROOT / 'range-metadata-v2/_detailed_license.csv',
    'metadata/ODAQ_license_disclaimer.txt': ROOT / 'range-metadata-v2/_license_disclaimer.txt',
}
for name, path in public_metadata.items():
    payload[name] = path.read_bytes()
report_path = ROOT / 'evaluation-v1/REPORT.json'
report = load(report_path)
assert sha(report_path) == '16683bed8e2f4830c3771736d2cac720aecb8f8ec530a304244e67f780a71ac4'
audit_path = ROOT / 'evaluation-independent-audit-v1/AUDIT.json'
assert sha(audit_path) == '19934f7c8d1c456f450bd27023a1c85a43fc01c83fd3aeac6509ec2860f50faa'
derived = {key: value for key, value in report.items() if key != 'prediction_origin'}
derived['derived_from_original_report_sha256'] = sha(report_path)
derived['sanitization'] = 'Removed runtime absolute prediction path only; no metric, failure, confidence interval or status was altered.'
payload['results/REPORT-PUBLIC.json'] = (json.dumps(derived, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
payload['results/INDEPENDENT-AUDIT.json'] = audit_path.read_bytes()
payload['results/JOINED-PUBLIC-CASES.json'] = (ROOT / 'evaluation-v1/JOINED-CASES.json').read_bytes()
pred = load(ROOT / 'blind-predictions-clock-v3/PREDICTIONS.json')
assert pred['status'] == 'complete_blind_diagnostic_predictions' and len(pred['batches']) == 23
scores = []; batch_origins = []
for batch in pred['batches']:
    score_path = Path(batch['scores']); guard_path = Path(batch['guard_receipt'])
    assert sha(score_path) == batch['scores_sha256'] and sha(guard_path) == batch['guard_receipt_sha256']
    actual = load(score_path); guard = load(guard_path)
    assert guard['status'] == 'complete' and guard['returncode'] == 0
    scores.extend(actual['segments'])
    batch_origins.append({'id': batch['id'], 'score_sha256': sha(score_path), 'guard_sha256': sha(guard_path),
                         'source_sha256': actual['source_sha256'], 'request_sha256': actual['request_sha256'],
                         'guard_status': guard['status'], 'guard_returncode': guard['returncode'],
                         'elapsed_seconds': guard['elapsed_seconds'], 'peak_rss_mib': guard['peak_process_tree_rss_mib']})
assert len(scores) == 184 and len({row['id'] for row in scores}) == 184
payload['results/BLIND-WINDOW-SCORES.json'] = (json.dumps({'scope': 'Public ODAQ only, no audio bytes or customer data',
    'scorer_sha256': pred['scorer_sha256'], 'protocol_sha256': pred['protocol_sha256'], 'segments': scores,
    'batch_receipt_hashes': batch_origins, 'professional_qualified': False}, indent=2, sort_keys=True) + '\n').encode()
payload['metadata/WINDOW-MAP.json'] = (ROOT / 'audio-prepared-v1/WINDOW-MAP.json').read_bytes()
checks = []
for folder in sorted((ROOT / 'checks').iterdir()):
    path = folder / 'CHECK.json'
    if not path.exists():
        continue
    record = load(path)
    checks.append({key: record[key] for key in ('exit_code', 'guard_receipt_sha256', 'guard_status', 'elapsed_seconds', 'peak_rss_mib')})
assert len(checks) == 3 and all(row['exit_code'] == 0 and row['guard_status'] == 'complete' for row in checks)
receipt = {'status': 'source_and_public_metadata_exported_no_audio_no_model_weights', 'source_validation': validation,
           'documentation_git_diff_check_exit': 0, 'supervised_checks': checks,
           'original_report_sha256': sha(report_path), 'original_audit_sha256': sha(audit_path),
           'scope': 'Diagnostic technical-fidelity benchmark; no production files, cloud guard changes, push or merge.',
           'excluded_noncommercial_conditions': 104, 'included_conditions': 136, 'professional_qualified': False,
           'attribution': ['Fraunhofer IIS ODAQ, https://zenodo.org/records/10405774; metadata CC BY 4.0; per-item notices retained.',
                           'Meta Audiobox Aesthetics, https://github.com/facebookresearch/audiobox-aesthetics; MIT code, CC BY 4.0 weights.']}
payload['VALIDATION.json'] = (json.dumps(receipt, indent=2, sort_keys=True) + '\n').encode()
inventory = {name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} for name, raw in sorted(payload.items())}
payload['MANIFEST.json'] = (json.dumps({'schema': 'djai.odaq.source_public_metadata_return.v1', 'files': inventory,
    'audio_included': False, 'model_weights_included': False, 'customer_recordings_included': False}, indent=2, sort_keys=True) + '\n').encode()
archive = OUT / 'odaq-source-public-metadata.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as target:
    for name, raw in sorted(payload.items()):
        target.writestr(name, raw)
with zipfile.ZipFile(archive) as target:
    assert target.testzip() is None
    assert set(target.namelist()) == set(payload)
    assert all(target.read(name) == raw for name, raw in payload.items())
returned = {'status': receipt['status'], 'archive': str(archive), 'sha256': sha(archive), 'bytes': archive.stat().st_size,
            'files': len(payload), 'professional_qualified': False}
(OUT / 'RETURN.json').write_text(json.dumps(returned, indent=2) + '\n')
print(json.dumps(returned, indent=2))
