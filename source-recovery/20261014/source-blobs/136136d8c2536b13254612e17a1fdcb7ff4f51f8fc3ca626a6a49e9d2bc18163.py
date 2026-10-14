"""Correct one admission status against the actual earned qualification."""
from pathlib import Path
import ast
import hashlib
import json
root = Path(r'C:\Users\Opera\Projects\DJAI')
path = root/'.runtime/dispatch_current116_pair_once.py'
old = path.read_bytes()
assert (len(old),hashlib.sha256(old).hexdigest()) == (9500,'d2c42baecf58e7d83d7f9027ae1c516ff65f17ea62ebb01c679dbf38fd2de4cf')
archive = root/'.runtime/frozen-unexecuted-current116-pair-operator-v1.py'
with archive.open('xb') as stream:stream.write(old)
actual = json.loads((root/'.runtime/pyin-canonical28-actual/QUALIFIED.json').read_bytes())['status']
assert actual == 'qualified_actual_canonical_linux_twenty_eight_software_controls'
needle = b'qualified_actual_canonical_twenty_eight_software_controls'
assert old.count(needle) == 1
body = old.replace(needle,actual.encode())
ast.parse(body)
compile(body,'current116 operator successor','exec')
assert path.read_bytes() == old and archive.read_bytes() == old
path.write_bytes(body)
print(json.dumps({'path':str(path),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),
                  'preserved_predecessor':str(archive),'change':'one exact earned status literal'}))
