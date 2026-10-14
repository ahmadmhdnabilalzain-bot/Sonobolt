from pathlib import Path
import ast
import hashlib

root = Path(r'C:\Users\Opera\Projects\DJAI')
body = (root / '.runtime/retain_prepared_mix_render11_stream.py').read_bytes()
assert len(body) == 5060 and hashlib.sha256(body).hexdigest() == 'ef2ef8cf608307a246de2c172b17264f96f29a12e346fc464dae40fbb5e29d23'
source = body.decode().replace('render11', 'render4')
source = source.replace('71a6651bf5e341088e1a68462e28a8d3', '1236fdd6279745889e5d7a56ab7e64f7')
source = source.replace('PREPARED_MIX_RENDER_ELEVEN_METADATA_', 'PREPARED_MIX_RENDER_FOUR_METADATA_')
source = source.replace('prepared-mix-render-eleven-original-metadata-stream-v1', 'prepared-mix-render-four-original-metadata-stream-v1')
ast.parse(source)
path = root / '.runtime/retain_prepared_mix_render4_stream.py'
with path.open('xb') as handle:
    handle.write(source.encode())
raw = path.read_bytes()
print(str(path), len(raw), hashlib.sha256(raw).hexdigest())
