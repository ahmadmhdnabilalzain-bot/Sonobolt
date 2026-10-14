"""Prepare a bounded metadata-only full-worker collector, no target execution."""
from pathlib import Path
import ast
import hashlib

root = Path(r'C:\Users\Opera\Projects\DJAI')
old = (root/'.runtime/collect_pyin_stage146_metadata.py').read_bytes()
text = old.decode()
text = text.replace('pyin-stage-diagnostic-677f7aea9e384c759da00004f6730e92', 'pyin-exact-full-worker-ae8b9addb1ef4d2ba9afb9eee55ea3f8')
text = text.replace('pyin-stage146-terminal-metadata.zip', 'pyin-full176-terminal-metadata.zip')
assert 'assert len(rows) == 4' in text
text = text.replace('assert len(rows) == 4', "assert len(rows) in ({5} if guard['status'] == 'complete' else {4,5,6})")
ast.parse(text)
compile(text, 'inactive_metadata_collector', 'exec')
target = root/'.runtime/collect_pyin_full176_metadata.py'
with target.open('xb') as stream:
    stream.write(text.encode())
print({'path': str(target), 'bytes': target.stat().st_size, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'executed': False})
