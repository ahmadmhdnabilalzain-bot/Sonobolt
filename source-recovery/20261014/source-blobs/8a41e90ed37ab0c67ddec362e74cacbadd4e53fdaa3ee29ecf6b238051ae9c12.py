"""Root-owned exact workflow installation after qualified integration gates."""
from pathlib import Path
import hashlib
import json
import os

root = Path.cwd().resolve()
assert str(root) == r'C:\Users\Opera\Projects\DJAI'
receipt = root / '.runtime/EARNED-CI-WORKFLOW-INSTALLATION.json'
assert not receipt.exists()
target = root / '.github/workflows/verify.yml'
new_target = root / '.github/workflows/qualify-integration.yml'
assert target.resolve() == target and new_target.parent.resolve() == new_target.parent
assert not new_target.exists()
old = target.read_bytes()
assert (len(old), hashlib.sha256(old).hexdigest()) == (26923, 'd4055f72ab0d89a7422cf415bbdb5119e08b7c67769adfc551ad98b1fbc38944')
replacement = (root / '.runtime/verify-workflow-stems25-review.yml').read_bytes()
qualification = (root / 'development/merge-qualification-bootstrap-candidate/qualify-workflow.yml').read_bytes()
assert (len(replacement), hashlib.sha256(replacement).hexdigest()) == (31905, 'c7300803a2242db955f2525ffbe40ffb4ec3fb9fcbfafdaa273ef65b718a704f')
assert (len(qualification), hashlib.sha256(qualification).hexdigest()) == (1368, '28f354d733aef36fe022cf8d26dd1cebe422072ec3c7273447aac6a3ce889306')
proofs = [
    ('.runtime/earned-integrated-full-effects-review/QUALIFIED.json', 12937, '3ac78280fa227a04e737355af38b5a6b14f59b6a4065c4f8b4d2907a6d946523'),
    ('.runtime/earned-integrated-focused-arabic-review/QUALIFIED.json', 14581, 'ef5d0b67c75ec3ee3fee47734d2f17f83ccb5d50cfb448961840c5068e040c36'),
    ('.runtime/earned-integrated-connected-review/QUALIFIED-COMPOSITE.json', 9601, '64052867baf1beb6d13509ad52dadaf427612ebcffeec27f2e4e55213b9b6f18'),
    ('.runtime/earned-public20-review/QUALIFIED-PRELIMINARY.json', 11092, '2a1b636ac97e09bec063a7579cabad6bba8979b16dd71dee1e9f16b7cb6f6a30'),
]
for name, size, sha in proofs:
    value = (root / name).read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == (size, sha)
with (root / '.runtime/verify-workflow-before-earned-integration.yml.txt').open('xb') as output:
    output.write(old)
with receipt.open('x', encoding='utf-8') as output:
    json.dump({'status': 'reserved_exact_workflow_installation_not_CI_success', 'merge_permitted': False, 'qualified_local_cloud_gates': proofs}, output, indent=2)
assert target.read_bytes() == old
with target.open('wb') as output:
    output.write(replacement)
    output.flush()
    os.fsync(output.fileno())
with new_target.open('xb') as output:
    output.write(qualification)
    output.flush()
    os.fsync(output.fileno())
assert target.read_bytes() == replacement and new_target.read_bytes() == qualification
print(json.dumps({'installed_exact_workflows': 2, 'github_CI_executed': False, 'merge_permitted': False}))
