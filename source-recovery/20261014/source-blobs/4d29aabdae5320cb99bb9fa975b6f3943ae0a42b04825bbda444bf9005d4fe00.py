from pathlib import Path
import ast
import hashlib

root = Path(r'C:\Users\Opera\Projects\DJAI')
body = (root / '.runtime/retain_prepared_mix_connected110_stream.py').read_bytes()
assert len(body) == 5400 and hashlib.sha256(body).hexdigest() == '4382d3b1c8124928dc2a1c85c240827fe2fb7c95c2ad70c9a1314ef3e7948e97'
source = body.decode()
source = source.replace('connected110', 'render11')
source = source.replace('prepared-mix-render11-stream-actual-9c848a203985436588c8700e8f371ed7', 'prepared-mix-render11-stream-actual-71a6651bf5e341088e1a68462e28a8d3')
source = source.replace('PREPARED_MIX_CONNECTED_110_METADATA_', 'PREPARED_MIX_RENDER_ELEVEN_METADATA_')
source = source.replace('prepared-mix-connected-110-original-metadata-stream-v1', 'prepared-mix-render-eleven-original-metadata-stream-v1')
source = source.replace("'candidate_rows': 158", "'candidate_rows': 159")
source = source.replace('jobs/[0-4]', 'jobs/[0-3]')
source = '\n'.join(line for line in source.splitlines() if not line.startswith(('producer_name = ', 'decoder_name = '))) + '\n'
source = source.replace(' or producer_name.fullmatch(name) or decoder_name.fullmatch(name)', '')
assert 'producer_name' not in source and 'decoder_name' not in source and 'connected110' not in source
assert '71a6651bf5e341088e1a68462e28a8d3' in source
ast.parse(source)
path = root / '.runtime/retain_prepared_mix_render11_stream.py'
with path.open('xb') as handle:
    handle.write(source.encode())
raw = path.read_bytes()
print(str(path), len(raw), hashlib.sha256(raw).hexdigest())
