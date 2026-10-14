"""Derive a source-only, once-used child software dispatcher."""
from pathlib import Path
import ast
import hashlib
import json

root = Path(r'C:\Users\Opera\Projects\DJAI')
original = (root / '.runtime/dispatch_jamalt_current_word_loader14.py').read_bytes()
assert (len(original), hashlib.sha256(original).hexdigest()) == (3952, '250f6b6e2154fecb1f25135df613cd5c3707b29868e757b02d4ffa4090a8599f')
prefix = original[:original.index(b'subprocess.run(')].decode()
prefix = prefix.replace('jamalt-current-word-loader-controls-candidate', 'jamalt-current-word-child-delegation-candidate')
prefix = prefix.replace('53685', '66956').replace('804955cd927fa2457f6a935d30866e5c6e8ac7300b956464d64d0389833bc3fa', '3d4bf1ad82cdb3d92555352302d74f854e899eb40cd9d6ff570576cace74ac48')
manifest = json.loads((root / 'development/jamalt-current-word-child-delegation-candidate/CONTROL-MANIFEST.json').read_bytes())
command = list(manifest['guard_command'])
assert command[0] == command[6] == '.venv/bin/python'
command[0] = command[6] = '/workspaces/djai-engine/.venv/bin/python'
body = prefix + "\nsubprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py', str(ROOT), FREEZE, str(FREEZE_BYTES), FREEZE_SHA, '331'], check=True)\n"
body += "manifest = read(MANIFEST, 7451, 'f993b64ff3367741bc4f4fcb375193299dd2bd73ef23f8afcda217eedbd44668')\nassert manifest['status'] == 'held_source_only_unexecuted'\nassert manifest['expected_counts'] == {'passed': 12, 'failed': 0, 'errors': 0, 'skipped': 0}\nassert len(manifest['expected_cases']) == 12\nassert manifest['limits'] == {'seconds': 600, 'memory_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}\n"
body += 'expected = ' + repr(command) + "\nobserved = list(manifest['guard_command'])\nassert observed[0] == observed[6] == '.venv/bin/python'\nobserved[0] = observed[6] = str(ROOT / '.venv/bin/python')\nassert observed == expected\n"
body += "for key in ('fresh_basetemp', 'junit_path'):\n    path = Path(manifest[key])\n    parents(path.parent)\n    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'\nassert manifest['environment'] == {'PYTHONPATH': '/workspaces/djai-engine/src', 'PYTHONDONTWRITEBYTECODE': '1'}\nenvironment = dict(os.environ, **manifest['environment'])\nfor key in ('PYTEST_ADDOPTS', 'PYTEST_PLUGINS', 'PYTEST_DEBUG', 'PYTHONSTARTUP'):\n    environment.pop(key, None)\nprint(json.dumps({'scope': 'twelve finite child software controls; controlled process and numerical/provider inputs, no authentic score', 'source_freeze': FREEZE_SHA, 'expected_case_count': 12, 'argv': expected, 'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)\nos.execvpe(expected[0], expected, environment)\n"
raw = body.encode()
ast.parse(raw)
path = root / '.runtime/dispatch_word_child12.py'
with path.open('xb') as stream:
    stream.write(raw)
print(json.dumps({'operator': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}))
