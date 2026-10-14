"""Admit two literal metadata leaves already bound by the regression freeze."""
from pathlib import Path
import ast
import hashlib
import json
root = Path(r'C:\Users\Opera\Projects\DJAI')
source = root / '.runtime/transfer_frozen_source_and_xml_packet_owned.py'
raw = source.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (5418, 'dad0edb169fac93f12ff2a5800307651d5b22af3a8fa6573596a9eae1bc5e13d')
old = b"if q.suffix not in ('.json', '.py', '.txt', '.md', '.toml', '.xml'):"
new = b"if q.suffix not in ('.json', '.py', '.txt', '.md', '.toml', '.xml') and name not in ('development/adjacent-set-ci-admission-candidate/Dockerfile', 'development/adjacent-tempo-set-performance-candidate/actual-failed212/state.tmp'):"
assert raw.count(old) == 1
body = raw.replace(old, new)
ast.parse(body)
compile(body, 'named metadata transfer source', 'exec')
target = root / '.runtime/transfer_frozen_source_named_metadata_packet_owned.py'
with target.open('xb') as stream:
    stream.write(body)
print(json.dumps({'path':str(target),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),
                  'change':'two exact frozen metadata filenames; unchanged transfer policy otherwise'}))
