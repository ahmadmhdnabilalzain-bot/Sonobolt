"""Adapt frozen causal tests to actual production imports; stdlib only."""
import ast
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
helper = root / '.runtime/staged-native-clock-contract/test_native_clock.py'
workers = root / '.runtime/staged-native-clock-workers/test_native_clock_workers.py'
assert hashlib.sha256(helper.read_bytes()).hexdigest() == '654ac3fa56ded24494709cedbaad409a95bf0457880a7268cbecfb26a8e9c1e5'
assert hashlib.sha256(workers.read_bytes()).hexdigest() == '6dd2ae7f1cf019720fb0235c366560abc6c263572fe3775032e44d9b77dd3efb'

def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new, 1)

text = helper.read_text(encoding='utf-8')
start = text.index('def load_candidate(path):')
end = text.index('    path = tmp_path/', start)
text = text[:start] + '''def case(tmp_path, *, channels=1, mp3=False):
    module = audio
''' + text[end:]
text = text.replace('import importlib.util\n', '').replace('import sys\n', '').replace('import uuid\n', '')
text = text.replace('HERE = Path(__file__).resolve().parent\nROOT = HERE.parents[1]\n', '')
text = replace_once(text, '    candidate,path,sha=case(tmp_path)\n    baseline,_,_,_=audio.load_audio(path)\n    calls=[]',
    "    pytest.importorskip('torch')\n    candidate,path,sha=case(tmp_path)\n    baseline,_,_,_=audio.load_audio(path)\n    calls=[]\n    original_clock = candidate.native_decoded_timeline")
text = replace_once(text, 'return candidate.native_decoded_timeline(source,expected_sha256=expected_sha256)',
    'return original_clock(source,expected_sha256=expected_sha256)')
text = replace_once(text, "    monkeypatch.setattr(audio,'native_decoded_timeline',shared,raising=False)\n    worker=load_candidate(HERE/'worker_candidate.py')",
    "    from djai import veracity_activity_worker as worker\n    monkeypatch.setattr(worker,'native_decoded_timeline',shared)")
text = replace_once(text, '"""Source-clock contract: genuine tiny decoders and explicit malformed streams."""',
    '"""Production source clock: genuine tiny decoders and explicit malformed streams."""')
ast.parse(text)
destination = root / 'tests/test_native_decoded_timeline.py'
assert not destination.exists()
destination.write_text(text, encoding='utf-8', newline='\n')

text = workers.read_text(encoding='utf-8')
start = text.index('def load(name):')
end = text.index("    source = tmp_path / 'native.wav'", start)
text = text[:start] + '''def load(name):
    return importlib.import_module('djai.' + Path(name).stem)


def source_case(tmp_path, monkeypatch, name, *, gapless=True):
''' + text[end:]
text = text.replace('import importlib.util\n', 'import importlib\n').replace('HERE = Path(__file__).resolve().parent\nROOT = HERE.parents[1]\n', '')
text = replace_once(text, 'def probe_case(tmp_path, monkeypatch):\n',
    "def probe_case(tmp_path, monkeypatch):\n    pytest.importorskip('torch')\n")
text = replace_once(text, '"""Actual small gapless decoding; learned execution only is substituted.',
    '"""Production workers with actual gapless decoding; learned execution is substituted.')
text = replace_once(text, 'remain genuine. Optional staged common helper is the other owner\'s literal\nmodule, not a reimplemented clock oracle; RED old workers never call it.',
    'remain genuine. Workers and the shared clock are imported from production.')
ast.parse(text)
destination = root / 'tests/test_native_clock_workers.py'
assert not destination.exists()
destination.write_text(text, encoding='utf-8', newline='\n')
print('Prepared two production regression modules from exact unchanged causal assertions.')
