import ast
import hashlib
import json
from pathlib import Path
root = Path(r'C:\Users\Opera\Projects\DJAI')
original = (root/'.runtime/install_public_harness_scoped_once.py').read_bytes()
assert len(original) == 9276 and hashlib.sha256(original).hexdigest() == 'f5d2b5573b5f034430fa8308297d0f06d1d4b27cb4d14beababda01b8ebd885d'
body = original.decode()
body = body.replace(".runtime/install_public_harness_scoped_once.py", ".runtime/install_public_harness_scoped_successor_once.py")
body = body.replace(".glob('*.py')", ".rglob('*.py')")
body = body.replace("    held.update(inventory)\n", "    require(sum(p.is_relative_to(ROOT/'src/djai') for p in inventory) == 116\n            and sum(p.is_relative_to(ROOT/'tests') for p in inventory) == 126, 'Exact canonical 116/126 inventory required.')\n    held.update(inventory)\n")
body = body.replace("    try:\n        for index, (target, before, after) in enumerate(materials):", "    result = None\n    result_proof = None\n    try:\n        for index, (target, before, after) in enumerate(materials):")
needle = "        print(json.dumps({'receipt': str(result), 'bytes': len(result_proof[0]), 'sha256': identity(result_proof[0])[1], 'status': receipt['status']}))\n"
assert body.count(needle) == 1
body = body.replace(needle, needle + "        final_proof()\n")
needle = "        # Preserve backups and any published successor. Never restore or remove\n"
assert body.count(needle) == 1
body = body.replace(needle, "        if result is not None and result_proof is not None:\n            remove_owned(result, result_proof[1][:4], result_proof[2])\n" + needle)
ast.parse(body)
path = root/'.runtime/install_public_harness_scoped_successor_once.py'
with path.open('xb') as stream:
    stream.write(body.encode())
print(json.dumps({'path': str(path), 'bytes': len(body.encode()), 'sha256': hashlib.sha256(body.encode()).hexdigest(), 'original_preserved': True}))
