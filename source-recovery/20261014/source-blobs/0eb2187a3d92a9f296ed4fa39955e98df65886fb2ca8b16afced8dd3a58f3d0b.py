import importlib.metadata as metadata,json
from pathlib import Path
found={}
for name in ('Cython','wheel','pytest-runner','mido','madmom'):
    try: found[name]=metadata.version(name)
    except metadata.PackageNotFoundError: pass
assert not found, 'Original missing dependency state differs: '+str(found)
active=[]
for item in Path('/proc').iterdir():
    if not item.name.isdigit(): continue
    try:
        args=(item/'cmdline').read_bytes().split(b'\0')
        if not args or b'python' not in args[0]: continue
        if any(arg.endswith(b'/scripts/run_guarded_check.py') or arg==b'scripts/run_guarded_check.py' or arg.endswith(b'/guard_b03.py') for arg in args):
            active.append({'pid':int(item.name),'arguments':[a.decode(errors='replace') for a in args if a]})
    except (FileNotFoundError,PermissionError,ProcessLookupError): pass
assert not active, 'An existing old-runtime guard is active: '+str(active)
print(json.dumps({'original_missing_dependencies_verified':True,'active_old_runtime_guards':active,'project_imports':False}))
