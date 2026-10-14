"""Only literal source derivation; no target imports or DSP."""
from pathlib import Path
import ast
import hashlib
import json

root = Path(r'C:\Users\Opera\Projects\DJAI')
template = (root / '.runtime/dispatch_jamalt_current_word_loader14.py').read_bytes()
assert (len(template), hashlib.sha256(template).hexdigest()) == (3952, '250f6b6e2154fecb1f25135df613cd5c3707b29868e757b02d4ffa4090a8599f')
prefix = template[:template.index(b'subprocess.run(')].decode()
prefix = prefix.replace('development/jamalt-current-word-loader-controls-candidate', 'development/constrained-coherent-anchor-cli-public-candidate')
prefix = prefix.replace('53685', '89785').replace('804955cd927fa2457f6a935d30866e5c6e8ac7300b956464d64d0389833bc3fa', 'ef306b13163d034d78b9b872f9ea95653eb959d3e1eac91c6b886c80ea84dcf7')
old = (root / '.runtime/dispatch_constrained_retained_public_waveform.py').read_bytes()
assert (len(old), hashlib.sha256(old).hexdigest()) == (5037, 'bdd44985a9bbd900fdfbb51f428652d2d0c5c4c7f467c7015936f280aab5742d')
old = old.decode()
admission = old[old.index('config = read('):old.index('subprocess.run(')]
admission = admission.replace("read({'path':str(config_path), 'bytes':args.admission_bytes, 'sha256':args.admission_sha256})", "read(config_path, 1109, 'f7f49c772feff28b45cc6208e0ebd55192d5f5b9bdfc2ee87f4e8f29ae0e4c19')")
admission = admission.replace("read(config['qualification_reference'])", "read(Path(config['qualification_reference']['path']), config['qualification_reference']['bytes'], config['qualification_reference']['sha256'])")
admission = admission.replace('model = read(row)', "model = read(Path(row['path']), row['bytes'], row['sha256'])")
manifest = json.loads((root / 'development/constrained-coherent-anchor-cli-public-candidate/CONTROL-MANIFEST.json').read_bytes())
body = prefix + "\nsubprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B',\n    '.runtime/preflight_frozen_source_owned.py', str(ROOT), FREEZE,\n    str(FREEZE_BYTES), FREEZE_SHA, '469'], check=True)\n"
body += "manifest = read(MANIFEST, 4007, '2a50811d208e7a98a23fbb2f78ef2d63c353e6032dce11bd728d2d3a7863e646')\n"
body += "assert manifest['expected_case_count'] == 1 and manifest['expected_failures'] == []\nassert manifest['status'] == 'held_source_only_pending_independent_review_and_actual_single_case'\nassert manifest['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}\n"
body += 'expected = ' + repr(manifest['command']) + '\nassert manifest[\'command\'] == expected\n'
body += 'expected_environment = ' + repr(manifest['environment']) + "\nassert manifest['environment'] == expected_environment\n"
body += "root = ROOT\nparent = ROOT / '.runtime/coherent-grid-model-publications/pair-a174072f74e34d1caa56f5814e9482d3'\nconfig_path = parent / 'ADMISSION.json'\n" + admission
body += "\nfor name in ('basetemp', 'junit'):\n    path = Path(manifest['scratch'][name])\n    parents(path.parent)\n    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'\n"
body += "environment = dict(os.environ)\nenvironment.update(expected_environment)\nfor name in ('PYTEST_ADDOPTS', 'PYTEST_PLUGINS', 'PYTEST_DEBUG', 'PYTHONSTARTUP'):\n    environment.pop(name, None)\nprint(json.dumps({'scope':'unchanged retained-original positive waveform case with admitted anchor CLI', 'source_freeze': FREEZE_SHA, 'expected_case_count': 1, 'argv': expected, 'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)\nos.execvpe(expected[0], expected, environment)\n"
raw = body.encode()
ast.parse(raw)
operator = root / '.runtime/dispatch_anchor_retained_public_waveform.py'
with operator.open('xb') as stream:
    stream.write(raw)
print(json.dumps({'operator': str(operator), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}))

source = (root / '.runtime/transfer_frozen_native_source_packet_owned.py').read_bytes()
assert (len(source), hashlib.sha256(source).hexdigest()) == (5546, '1db1e57318b8840fc08b834af3dda83b5033834dabef97a8e9dae37004d1c68d')
before = b"'.cpp', '.h', '.diff')"
after = b"'.cpp', '.h', '.diff', '.xml')"
assert source.count(before) == 1
successor = source.replace(before, after)
assert successor.replace(after, before) == source
ast.parse(successor)
helper = root / '.runtime/transfer_frozen_native_and_xml_packet_owned.py'
with helper.open('xb') as stream:
    stream.write(successor)
print(json.dumps({'helper': str(helper), 'bytes': len(successor), 'sha256': hashlib.sha256(successor).hexdigest(), 'sole_xml_suffix_delta_reverse_exact': True}))
