"""Preserve reached endpoint assertions with production worker imports."""
import ast
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = root / '.runtime/staged-native-clock-endpoint-corrected'
manifest = json.loads((folder / 'GREEN-FREEZE.json').read_bytes())
source = folder / 'test_lyric_endpoint.py'
raw = source.read_bytes()
assert {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} == manifest['files'][source.name]
before = raw.decode('utf-8')
start = before.index('HERE=Path(__file__).resolve().parent')
end = before.index('\ndef case(', start)
after = before[:start] + '''import test_native_clock_workers as f


@pytest.fixture(autouse=True)
def endpoint_frame_geometry(monkeypatch):
    # Isolate the natural ceil-resampling geometry to these four tests.
    monkeypatch.setattr(f, 'FRAMES', 44118)
''' + before[end:]
after = after.replace('import importlib.util\n', '').replace('from pathlib import Path\n', '').replace('import sys\n', '').replace('import uuid\n', '')

def assertions(text):
    tree = ast.parse(text)
    return {node.name: [ast.dump(item) for item in ast.walk(node) if isinstance(item, ast.Assert)]
        for node in tree.body if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')}

assert assertions(before) == assertions(after)
target = root / 'tests/test_native_clock_endpoints.py'
assert not target.exists()
target.write_text(after, encoding='utf-8', newline='\n')

folder = root / '.runtime/staged-native-clock-word-boundary'
manifest = json.loads((folder / 'GREEN-FREEZE.json').read_bytes())
source = folder / 'test_word_boundary.py'
raw = source.read_bytes()
assert {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} == manifest['files'][source.name]
before = raw.decode('utf-8')
start = before.index('HERE=Path(__file__).resolve().parent')
end = before.index('DURATION=', start)
after = before[:start] + 'from djai import lyrics_worker as worker\n' + before[end:]
after = after.replace('import importlib.util\n', '').replace('from pathlib import Path\n', '').replace('import sys\n', '').replace('import uuid\n', '')
assert assertions(before) == assertions(after)
target = root / 'tests/test_lyric_word_boundaries.py'
assert not target.exists()
target.write_text(after, encoding='utf-8', newline='\n')
print('Prepared seven permanent production cases with unchanged assertions.')
