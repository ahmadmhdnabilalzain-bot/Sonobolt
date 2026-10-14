"""Describe the exact41 CI delta after the separately reviewed21 foundation."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent/'recursive-archive-successor'


def ref(path):
    raw=(ROOT/path).read_bytes()
    return {'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


foundation_path='.runtime/canonical128-isolated-installation-preparation/MANIFEST.json'
foundation=json.loads((ROOT/foundation_path).read_bytes())
proposal=json.loads((HERE/'SOURCE-PROPOSAL.json').read_bytes())
foundation_targets={r['target']:r for r in foundation['targets']}
targets=[]
for row in proposal['targets']:
    if row['target'] in foundation_targets:
        assert row['after']==dict(foundation_targets[row['target']]['after'],path=row['target'])
    else:
        assert row['before'] is not None
        assert ref(row['target'])==row['before']
        assert ref(row['proposed']['path'])==row['proposed']
        targets.append(row)
assert len(targets)==41
value={'schema':'canonical128-isolated-review-ci41-installation-delta-v1','status':'source_plan_only_no_invocation',
    'target_root':'C:/Users/Opera/Projects/DJAI-prepared-production-review',
    'head_unchanged':'799b02783963bfb45860f9eb19f8088c885f9ec9',
    'branch':'codex/prepared-entry-production-integration',
    'foundation_reference':ref(foundation_path),
    'source_proposal_reference':ref((HERE/'SOURCE-PROPOSAL.json').relative_to(ROOT).as_posix()),
    'after_epoch_reference':ref((HERE/'PROSPECTIVE-EPOCH.json').relative_to(ROOT).as_posix()),
    'expected_before_dirty_paths':sorted(foundation_targets),
    'expected_after_dirty_paths':sorted(r['target'] for r in proposal['targets']),
    'targets':targets,'replacement_count':41,'new_file_count':0,
    'conditions':['Require independently reviewed exactCI source proposal before any copy.',
        'Reprove all21 installed foundation bodies,128/127/53 membership, original branch/HEAD and empty index; preserve unrelated changes by refusing mismatches.',
        'Capture original41 owners and rollback bytes; exclusive same-filesystem staging and exact readback before each serialized replacement.',
        'Reprove all62 proposed target bodies and complete308 source epoch; staged index remains untouched.',
        'Mandatory genuine public positive gates remain unchanged; no canonical activation or mainmerge clearance from this source installation.'],
    'scope':'Concrete next allowlist for the isolated review worktree only; no operator invoked, canonical checkout unchanged.'}
raw=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
with (HERE/'INSTALLATION-DELTA.json').open('xb') as stream:stream.write(raw)
print(json.dumps(ref((HERE/'INSTALLATION-DELTA.json').relative_to(ROOT).as_posix())))
