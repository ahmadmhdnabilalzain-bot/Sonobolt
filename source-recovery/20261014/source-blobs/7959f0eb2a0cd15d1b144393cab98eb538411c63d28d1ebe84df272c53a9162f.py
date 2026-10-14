"""Extract only independently reviewed read-only process observation; stdlib only."""
import ast
import hashlib
import json
from pathlib import Path
root=Path(r'C:\Users\Opera\Projects\DJAI')
body=(root/'.runtime/archive_four_terminal_scratch_once.py').read_bytes()
assert len(body)==12585 and hashlib.sha256(body).hexdigest()=='0155ae9fa1906304bc1c7114d97b22f09e1ac7d50fa58def349176c54d955d9a'
text=body.decode();tree=ast.parse(text)
names={'ROOT','NAMES','BASE'}
constants=[ast.get_source_segment(text,n) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id in names for x in n.targets)]
functions=[ast.get_source_segment(text,n) for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('check','no_owned_users')]
assert len(constants)==3 and len(functions)==2
probe=('import os\nimport json\nfrom pathlib import Path\n'+'\n'.join(constants+functions)+'\nprint(json.dumps(no_owned_users(),sort_keys=True))\n').encode()
ast.parse(probe)
with (root/'.runtime/probe_four_cold_roots_processes.py').open('xb') as stream:stream.write(probe)
print(json.dumps({'bytes':len(probe),'sha256':hashlib.sha256(probe).hexdigest()}))
