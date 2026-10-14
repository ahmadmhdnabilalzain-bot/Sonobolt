"""Record earned controlled outcomes and pending exact CI diagnostic."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
root = Path(r'C:\Users\Opera\Projects\DJAI')
specs = [('.runtime/prepared-entry578-actual/QUALIFIED.json',15769,'ca7e74663f4347def189272edb07af3b28a355b7761ce91a997edb5afe2c07c2'),
    ('.runtime/discovery-retention262-actual/QUALIFIED.json',9498,'cb1c241995e91f63e29c97aa158f7299e1d35012164a5d4c908e4873c515ea96')]
for name, size, digest in specs:
    body = (root/name).read_bytes()
    assert (len(body),hashlib.sha256(body).hexdigest()) == (size,digest)
addition = '''

### Proportional TEST9 successor: independently qualified 9 PASS

Original source568 failure remains unchanged. The fresh source578 successor changes only the generic
bass presence positions to `(bars, 2*bars, 3*bars)` plus source/admission metadata. All original presence
thresholds, the fixed 0.015 ratio allowance, fixtures, preparation and renderer remain unchanged.
Guard `f9a5aa92e803485781759fe2eadcb24d` completed in 209.323343176 seconds at 610.73046875 MiB,
under original 600/3072/256/min1536 limits. Both original stream hashes and source116 postinventory
are present and verified. Its 1,133,528-byte metadata ZIP (SHA `ae124176bf4fbced7fc882c31c82d01add5e20ae57e5c53e87b9f57b26ad5b1f`)
contains 132 payloads and one manifest. Independent `.runtime/prepared-entry578-actual/QUALIFIED.json`
is 15,769 bytes, SHA `ca7e74663f4347def189272edb07af3b28a355b7761ce91a997edb5afe2c07c2`.

All nine exact cases passed. Both controlled positive controllers completed and cleaned up; unknown wet
tail returned unsupported without a playable render and cleaned up. Four-bar ratios remain
0.0605408642/0.1561124531/0.8437606612/0.9392414380. Eight-bar ratios are
0.0639151381/0.1564530321/0.8437585966/0.9392797855. Both satisfy the saved smoothstep bounds,
which are disjoint from the linear counterfactual bands. This earns finite controlled TEST evidence;
it does not activate the public feature or establish natural accuracy, genre coverage or expert quality.

### Discovery original-read reuse: actual ten controls PASS, still inactive

Guard `296e46d8c70e41368ddc87145330e2eb` completed at 2.616234756 seconds / 55.16796875 MiB.
The original ten IDs all passed without errors/skips; both recorded stream digests and source116 match.
The metadata audit `.runtime/discovery-retention262-actual/QUALIFIED.json` is 9,498 bytes,
SHA `cb1c241995e91f63e29c97aa158f7299e1d35012164a5d4c908e4873c515ea96`. The source/test author
audited this outcome, separately from independent source and operator peers. This proves the controlled
identity, callback, clock and deadline behavior, with no speedup or natural-pair completion credit.

### Current CI harness and public verifier corrections remain under verification

The controlled pair fixture now calls the existing `mix_job.analyze_automatic` seam through its wrapper,
preserving recurrence attachment and all original assertions. Local/cloud original backups and stages
are retained. The selector admission was updated to exact116/126 plus five fixture leaves; cloud old
114/125 `SOURCE-ORIGIN.json` remains historical. A fresh 42-case fail-fast diagnostic is running.

The public 2/3/20 attempt `evaluation-a358d39d0dab456f99035f2f280858b4` failed after its two-source
controller rendered and cleaned up. Its wrapper rejected `deadline-started == 600` because stored
floating values subtract to 600.0000000000009. The exact controller writer form `deadline == started+600`
is true; prospective correction has zero tolerance and no budget change. The original failed metadata
was archived before any correction. Three/twenty-source acceptance remains unearned, as does fully green CI.
'''
doc = root/'docs/PROGRESS.md'
old = doc.read_bytes()
assert b'### Proportional TEST9 successor: independently qualified 9 PASS' not in old
doc.write_bytes(old+addition.encode())
patch = {'active_numerical_jobs':1, 'current_job': {'kind':'technique_current247_selected42_failfast', 'session_id':8014, 'attempt':'159234833b2d40e7a2074dbf8577797a', 'status':'running_no_terminal_credit', 'original_limits':True},
    'prepared_entry578_actual9': {'path':specs[0][0], 'bytes':specs[0][1], 'sha256':specs[0][2], 'status':'qualified9pass_controlled_TEST_only_no_activation'},
    'discovery_retention262_actual10': {'path':specs[1][0], 'bytes':specs[1][1], 'sha256':specs[1][2], 'status':'qualified10pass_private_controls_not_speedup_or_natural_acceptance'},
    'public_a358_original_archive': {'path':'.runtime/public-a358-original-actual/actual-metadata.zip', 'bytes':961839, 'sha256':'04fd59fc2de9765ecf24f7b55a3299ad4e57e2bbf8a690ab194535dd55b5f5fe', 'status':'retained_failed_original_independent_qualification_pending'},
    'merge_clearance':False}
path = root/'.runtime/checkpoint-prepared578-and-discovery10-qualified.json'
with path.open('x',encoding='utf-8') as stream:
    json.dump(patch,stream,sort_keys=True,indent=2)
    stream.write('\n')
subprocess.run([sys.executable,'-I','-B',str(root/'.runtime/record_checkpoint_metadata_patch.py'),str(path)],check=True)
print('Controlled qualification evidence appended; documentation check required.')
