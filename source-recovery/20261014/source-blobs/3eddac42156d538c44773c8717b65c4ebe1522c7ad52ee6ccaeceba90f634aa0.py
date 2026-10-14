"""Narrow inactive cold archival scope and add same-user no-reader/writer preflight."""
from pathlib import Path
import hashlib
import json
import ast
root=Path(r'C:\Users\Opera\Projects\DJAI')
original=root/'.runtime/archive_five_terminal_scratch_once.py'
body=original.read_bytes()
assert len(body)==10633 and hashlib.sha256(body).hexdigest()=='d23e70da2cf4d2e79da3b48f4de6a50a647d2c869e55a8367202bb4dfba159d0'
text=body.decode()
text=text.replace(" 'queue-integrity-fullsuite-cc873f0bc2634a2c887f6ad47ee348fa',\n 'current-library_sixteen-f389e01cb712453f9b67cf2960d0a616')"," 'queue-integrity-fullsuite-cc873f0bc2634a2c887f6ad47ee348fa')")
text=text.replace('five','four').replace('Five','Four')
text=text.replace("rows=[];total=0\n    for name", "rows=[];total=0;device=BASE.lstat().st_dev\n    for name")
text=text.replace("p=pending.pop();s=p.lstat();relative=p.relative_to(BASE).as_posix()", "p=pending.pop();s=p.lstat();relative=p.relative_to(BASE).as_posix()\n            check(s.st_dev==device,'Unexpected mount boundary')")
position=text.index('def expired(')
text=text[:position]+'''def no_owned_users():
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
''' +text[position:]
text=text.replace("rows,total=inventory();check(total>=1024**3,'Unexpected small cold input set')", "state['before_inventory_process_observation']=no_owned_users()\n        rows,total=inventory();check(total>=1024**3,'Unexpected small cold input set')")
text=text.replace("current,current_total=inventory()", "state['before_retirement_process_observation']=no_owned_users()\n        current,current_total=inventory()")
text=text.replace("'source_model_or_current_evaluation_paths_retired':False", "'active_sources_current_models_or_current_evaluation_roots_retired':False")
target=root/'.runtime/archive_four_terminal_scratch_once.py'
after=text.encode();ast.parse(after)
with target.open('xb') as stream:stream.write(after)
print(json.dumps({'path':target.relative_to(root).as_posix(),'bytes':len(after),'sha256':hashlib.sha256(after).hexdigest()}))
