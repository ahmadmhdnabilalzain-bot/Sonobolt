"""Pinned original proof helpers; no replacement of canonical modules."""
from pathlib import Path
import sys
import hashlib
from types import ModuleType
from . import authority as a
_BOUND=None

def load():
    global _BOUND
    pins,pin=a.read(a.reference(a.HERE/'REUSE-PINS.json'))
    row=pins['files'][0];proof=a.prove({k:v for k,v in dict(row,path=str(a.ROOT/row['path'])).items() if k in ('path','bytes','sha256')})
    with Path(proof['path']).open('rb') as handle:body=handle.read(a.MAX_JSON+1)
    if len(body)!=proof['bytes'] or hashlib.sha256(body).hexdigest()!=proof['sha256']:raise ValueError('Original helper buffer changed.')
    a.prove(proof)
    if _BOUND is None:
        name=__package__+'._original_intro_proof'
        if name in sys.modules:raise ValueError('Original helper namespace occupied.')
        module=ModuleType(name);module.__file__=proof['path'];module.__package__=__package__;sys.modules[name]=module
        try:exec(compile(body,proof['path'],'exec'),module.__dict__)
        except BaseException:sys.modules.pop(name,None);raise
        functions=tuple(getattr(module,k) for k in ('_proof','_verify','_source','_read','_buffer','_digest','_stamp'))
        _BOUND=(module,functions)
    module,functions=_BOUND
    if functions!=tuple(getattr(module,k) for k in ('_proof','_verify','_source','_read','_buffer','_digest','_stamp')):
        raise ValueError('Original proof helper binding changed.')
    return module
