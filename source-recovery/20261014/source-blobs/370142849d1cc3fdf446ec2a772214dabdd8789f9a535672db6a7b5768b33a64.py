from pathlib import Path
import ast, hashlib, json

base = Path('.runtime/discovery-current-pyin28-preparation/same-size-successor')
association = json.loads((base/'SOURCE-ASSOCIATION.json').read_bytes())
rows = association['transfer_allowlist']
assert len(rows) == 12
archive = base/'source-packet.zip'
assert (archive.stat().st_size, hashlib.sha256(archive.read_bytes()).hexdigest()) == (110809, '204060c1a709544c82f87e9aeb15a657d375a6b059e8cd20cfb0c508f656d87a')
for row in rows:
    raw = (base/'packet'/row['path']).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256'])
old = Path('.runtime/discovery-retention-tmp-installation-successor/root_unpack_tmp_packet.py').read_text(encoding='utf-8')
start = old.index('BASE=Path(')
end = old.index('\nrequire(sys.version_info', start)
body = old[:start] + 'BASE=Path('+repr(association['metadata_root'])+')\nZIP=Path('+repr(association['metadata_root']+'-source.zip')+')\nROWS=json.loads('+repr(json.dumps(rows))+')' + old[end:]
body = body.replace("(62496,'225089ad6f9a5d2da5b911dba86e81115eec93947f0495549a3987d12942fa0e')", "(110809,'204060c1a709544c82f87e9aeb15a657d375a6b059e8cd20cfb0c508f656d87a')")
body = body.replace('==16', '==12').replace('sixteen', 'twelve')
ast.parse(body)
path = base/'root_unpack_tmp_packet.py'
assert not path.exists()
path.write_text(body, encoding='utf-8', newline='')
print(json.dumps({'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'transfer_rows':len(rows)}))
wrapper = '''import os, subprocess, sys
os.chdir('/workspaces/djai-engine')
raise SystemExit(subprocess.run(sys.argv[1:], cwd='/workspaces/djai-engine').returncode)
'''
ast.parse(wrapper)
path = base/'root_cwd_wrapper.py'
assert not path.exists()
path.write_text(wrapper, encoding='utf-8', newline='')
print(json.dumps({'wrapper_bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}))
