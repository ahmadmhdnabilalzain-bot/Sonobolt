"""Add exact original failure evidence to the checkpoint and progress log."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

root = Path(r'C:\Users\Opera\Projects\DJAI')
qpath = root/'.runtime/prepared-entry568-original-test9/FAILED-QUALIFIED.json'
q = qpath.read_bytes()
assert len(q) == 23402 and hashlib.sha256(q).hexdigest() == '3cdc0dee9423b5dd07e0c00aec108115c05aa4c8c715bdbd1fdb6c535ebecbad'
text = '''

### Original private prepared-entry TEST9: qualified 8 PASS / 1 FAIL

The original source568 run is preserved in `.runtime/prepared-entry568-original-test9/actual-metadata.zip`
(1,128,586 bytes, SHA-256 `0b981f1413436ed506cfaff532d4e71be8cb83b42cc804b7b47f63b0f475bad9`).
Independent `FAILED-QUALIFIED.json` (23,402 bytes, SHA-256 `3cdc0dee9423b5dd07e0c00aec108115c05aa4c8c715bdbd1fdb6c535ebecbad`)
checks all nine case IDs, 131 metadata payloads/132 ZIP members, CRCs, source568/current116/126,
three controllers and original guard `e05cafc9928d45869aadaff836f14873`.
The failed guard took 208.712515847 seconds and peaked at 598.11328125 MiB under unchanged limits.
Its missing terminal stream digests and source postinventory remain explicit omissions.

P2[4] measured bass ratios 0.0605408642, 0.1561124531, 0.8437606612 and 0.9392414380.
All are inside the recorded smoothstep bounds, which exclude the corresponding linear bands.
P2[8] fails the old fixed-pulse4 presence check (0.0008869396358608951 requires >0.001),
before reading, publishing or asserting the eight-bar ratio observations. No eight-bar ratio file exists.
This is controlled TEST audio evidence only, with no natural-track, public activation or merge credit.

The original collector refused four pytest `current` symlinks before publication. A distinct source-reviewed
collector retained their original identities and literal direct sibling targets, excluded them from traversal,
and successfully collected the original metadata. No numerical rerun or source568 mutation occurred.
The prospective test correction samples `(bars, 2*bars, 3*bars)`, preserving the four-bar points and making
the eight-bar presence points proportional; the fixed 0.001 presence and 0.015 ratio tolerances remain.
No corrected eight-bar pass is yet earned.

Separately, an inactive harness successor patches the new two-source entrypoint for the existing synthetic
detector fixture. It preserves source order, shared budget, three-source behavior, renderers and assertions.
This closes an observed fixture seam; it does not diagnose every failure in the cancelled CI Repair run.
The inactive discovery-retention successor is source-reviewed for ten controls but has no execution,
measured speedup, or natural-pair completion credit yet. Exact-head CI remains FAILED; no merge.
'''
doc = root/'docs/PROGRESS.md'
old = doc.read_bytes()
assert b'### Original private prepared-entry TEST9: qualified 8 PASS / 1 FAIL' not in old
doc.write_bytes(old + text.encode())
patch = {'active_numerical_jobs': 0, 'current_job': None,
    'prepared_entry568_original_test9_qualification': {'path': str(qpath.relative_to(root)), 'bytes': len(q), 'sha256': hashlib.sha256(q).hexdigest(), 'status': 'qualified_8_pass_1_fail_8bar_ratio_unreached', 'archive': {'path': '.runtime/prepared-entry568-original-test9/actual-metadata.zip', 'bytes': 1128586, 'sha256': '0b981f1413436ed506cfaff532d4e71be8cb83b42cc804b7b47f63b0f475bad9'}},
    'prepared_entry568_original_collector': 'original_refused_four_pytest_aliases_before_publication; distinct_reviewed_alias_successor_collected_unchanged_original_run',
    'next_authorized_work': ['source-preserving proportional TEST9 successor', 'finite discovery-retention ten controls', 'scoped public validator and synthetic harness correction then actual verification'],
    'merge_clearance': False}
path = root/'.runtime/checkpoint-prepared-entry568-qualified-failure.json'
with path.open('x', encoding='utf-8') as stream:
    json.dump(patch, stream, indent=2, sort_keys=True)
    stream.write('\n')
subprocess.run([sys.executable, '-I', '-B', str(root/'.runtime/record_checkpoint_metadata_patch.py'), str(path)], check=True)
print('Additive progress evidence and retained checkpoint patched; documentation check remains required.')
