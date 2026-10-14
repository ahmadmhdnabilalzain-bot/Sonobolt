import ast, hashlib, json, pathlib
root = pathlib.Path(__file__).resolve().parent
changes = [
 ('transfer_frozen_metadata_packet.py', 'transfer_frozen_metadata_packet_owned.py',
  "value.get('owned',value.get('files',[]))", "value.get('owned',value.get('owned_files',value.get('files',[])))"),
 ('preflight_frozen_source.py', 'preflight_frozen_source_owned.py',
  "rows = freeze['files'] + freeze['external_files']", "rows = freeze.get('owned',freeze.get('owned_files',freeze.get('files',[]))) + freeze.get('external',freeze.get('external_files',[]))")
]
for old, new, find, replacement in changes:
    raw = (root / old).read_bytes()
    assert raw.count(find.encode()) == 1
    successor = raw.replace(find.encode(), replacement.encode())
    ast.parse(successor)
    with (root / new).open('xb') as f:
        f.write(successor)
    print(json.dumps({'source':old,'successor':new,'bytes':len(successor),'sha256':hashlib.sha256(successor).hexdigest(),'only_changed':find+' -> '+replacement,'target_imports':False}))
