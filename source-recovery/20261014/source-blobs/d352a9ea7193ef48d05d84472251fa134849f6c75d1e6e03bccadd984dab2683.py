import os
import json
from pathlib import Path
ROOT=Path('/workspaces/djai-engine')
NAMES=(
 'installed-full-suite-a59a41ffe3ff4a84937a19f190d986b9',
 'turbo-full-7bd79b7a2eb7489bba73a430f25b2782',
 'queue-full_permanent_suite-4c5f37b2bfc548c3a87da4a845e0d53e',
 'queue-integrity-fullsuite-cc873f0bc2634a2c887f6ad47ee348fa')
BASE=ROOT/'.runtime/verification-workspaces'
def check(ok,message):
    if not ok:raise ValueError(message)
def no_owned_users():
    """Reject every observable same-user cwd/FD in exact trees; do not expose commands."""
    checked=0
    roots=[str(BASE/name) for name in NAMES]
    def inside(value):
        return any(value==p or value.startswith(p+'/') for p in roots)
    for proc in Path('/proc').iterdir():
        if not proc.name.isdecimal():continue
        try:
            if proc.stat().st_uid!=os.getuid():continue
            cwd=os.readlink(proc/'cwd')
            check(not inside(cwd),'Same-user process cwd still uses cold input')
            for fd in (proc/'fd').iterdir():
                try:value=os.readlink(fd)
                except FileNotFoundError:continue
                check(not inside(value),'Same-user process FD still uses cold input')
            checked+=1
        except FileNotFoundError:continue
        except PermissionError as error:raise ValueError('Cannot observe same-user cold-input process') from error
    return {'same_user_observed_processes':checked,'scope':'Observable same-user cwd/FD; other-user/kernel/unobserved process access not asserted.'}
print(json.dumps(no_owned_users(),sort_keys=True))
