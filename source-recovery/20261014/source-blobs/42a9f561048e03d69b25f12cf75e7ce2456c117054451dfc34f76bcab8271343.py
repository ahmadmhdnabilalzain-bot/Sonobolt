"""Literal metadata collector adaptation; no target execution."""
from pathlib import Path
import ast
import hashlib
root = Path(r'C:\Users\Opera\Projects\DJAI')
body = (root / '.runtime/collect_anchor_waveform_metadata.py').read_bytes()
body = body.replace(b"import zipfile\n", b"import zipfile\nimport sys\n")
body = body.replace(b"rubberband-anchor-waveforms-d2d2c6b5c9de498d88e0fc1395904b52", b"anchor-retained-positive-f8a40c24da4a49d79a2c83577dfcdaf5")
body = body.replace(b'rubberband-anchor-waveform-terminal-metadata', b'anchor-public-terminal-metadata')
assert body.count(b'rows = []') == 1
body = body.replace(b'rows = []', b"guard_path = Path(sys.argv[1])\nguard_path.relative_to(ROOT / '.runtime/verification')\nassert guard_path.name == 'result.json'\nguard = json.loads(guard_path.read_bytes())\nassert guard['status'] in ('complete', 'failed') and type(guard['returncode']) is int\nassert Path.cwd() == ROOT\nrows = []")
ast.parse(body)
path = root / '.runtime/collect_anchor_public_metadata.py'
with path.open('xb') as stream:
    stream.write(body)
print({'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(), 'post_exit_metadata_only': True})
