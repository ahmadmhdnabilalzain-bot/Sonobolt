"""Remove only the newly created unused lib64 alias after actual path review."""
from pathlib import Path
import json
import os
import sys
import sysconfig
root = Path('/workspaces/djai-engine/.runtime/spleeter-runtime-v1')
if Path(sys.prefix) != root or root.resolve() != root:
    raise ValueError('Unexpected isolated prefix')
paths = sysconfig.get_paths()
expected_site = str(root/'lib/python3.11/site-packages')
if paths['purelib'] != expected_site or paths['platlib'] != expected_site:
    raise ValueError('lib64 may be an active sysconfig dependency')
alias = root/'lib64'
before = alias.lstat()
if not alias.is_symlink() or alias.readlink() != Path('lib') or alias.resolve() != root/'lib':
    raise ValueError('Unexpected alias; no removal authorized')
after = alias.lstat()
if (before.st_dev,before.st_ino) != (after.st_dev,after.st_ino):
    raise ValueError('Alias identity changed')
alias.unlink()
if os.path.lexists(alias) or not (root/'lib').is_dir():
    raise ValueError('Alias removal postcondition failed')
receipt = {'removed_alias':str(alias),'target':'lib','target_preserved':True,
           'reason':'fresh venv compatibility alias unused by actual purelib/platlib',
           'prefix':sys.prefix,'base_prefix':sys.base_prefix,'sysconfig':paths}
destination = root.parent/'spleeter-setup/alias-review.json'
with destination.open('x') as stream:
    json.dump(receipt,stream,indent=2)
print(json.dumps(receipt))
