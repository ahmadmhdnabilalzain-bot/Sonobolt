"""One-use bounded software diagnosis; a failing run remains a failed run."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/constrained-coherent-anchor-cli-public-candidate/SOURCE-FREEZE.json'
FREEZE_BYTES = 89785
FREEZE_SHA = 'ef306b13163d034d78b9b872f9ea95653eb959d3e1eac91c6b886c80ea84dcf7'
MANIFEST = ROOT / 'development/constrained-coherent-anchor-cli-public-candidate/CONTROL-MANIFEST.json'


def parents(path):
    result = []
    for node in [path, *path.parents]:
        item = node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True) == node
        result.append((str(node), item.st_dev, item.st_ino, item.st_mode))
    return result


def read(path, size, digest, *, decode=True):
    ancestry = parents(path.parent)
    first = path.lstat()
    assert stat.S_ISREG(first.st_mode) and first.st_nlink == 1
    assert path.resolve(strict=True) == path
    fields = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                           item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == fields(first)
        body = stream.read(size + 1)
        assert fields(os.fstat(stream.fileno())) == fields(first)
    assert fields(path.lstat()) == fields(first) and parents(path.parent) == ancestry
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    return json.loads(body) if decode else body


read(ROOT / 'scripts/run_guarded_check.py', 5768,
    '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e', decode=False)
read(ROOT / '.runtime/preflight_frozen_source_owned.py', 1378,
    '1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d', decode=False)

subprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B',
    '.runtime/preflight_frozen_source_owned.py', str(ROOT), FREEZE,
    str(FREEZE_BYTES), FREEZE_SHA, '469'], check=True)
manifest = read(MANIFEST, 4007, '2a50811d208e7a98a23fbb2f78ef2d63c353e6032dce11bd728d2d3a7863e646')
assert manifest['expected_case_count'] == 1 and manifest['expected_failures'] == []
assert manifest['status'] == 'held_source_only_pending_independent_review_and_actual_single_case'
assert manifest['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}
expected = ['/workspaces/djai-engine/.venv/bin/python', '-B', '/workspaces/djai-engine/scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q', 'development/constrained-coherent-anchor-cli-public-candidate/test_public_route.py::test_retained_two_originals_shared_tempo_return_and_exact_audio', '--basetemp=/workspaces/djai-engine/.runtime/verification-workspaces/anchor-retained-positive-f8a40c24da4a49d79a2c83577dfcdaf5', '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/anchor-retained-positive-f8a40c24da4a49d79a2c83577dfcdaf5.xml']
assert manifest['command'] == expected
expected_environment = {'PYTHONPATH': '/workspaces/djai-engine/src', 'PYTHONDONTWRITEBYTECODE': '1', 'DJAI_GRID_MODELS_ADMISSION': '/workspaces/djai-engine/.runtime/coherent-grid-model-publications/pair-a174072f74e34d1caa56f5814e9482d3/ADMISSION.json', 'DJAI_GRID_MODELS_ADMISSION_BYTES': '1109', 'DJAI_GRID_MODELS_ADMISSION_SHA256': 'f7f49c772feff28b45cc6208e0ebd55192d5f5b9bdfc2ee87f4e8f29ae0e4c19'}
assert manifest['environment'] == expected_environment
root = ROOT
parent = ROOT / '.runtime/coherent-grid-model-publications/pair-a174072f74e34d1caa56f5814e9482d3'
config_path = parent / 'ADMISSION.json'
config = read(config_path, 1109, 'f7f49c772feff28b45cc6208e0ebd55192d5f5b9bdfc2ee87f4e8f29ae0e4c19')
assert config['schema'] == 'coherent-grid-prepublished-pair-admission-v1'
assert config['production_activation'] is False and config['music_quality'] == 'unknown'
expected_models = [
    {'path': str(parent / 'model-0.json'), 'bytes': 27862, 'sha256': '16376c05fea83fc1511643f56a1d2db7a4079289796f7ebc5d75db8663ed0b60'},
    {'path': str(parent / 'model-1.json'), 'bytes': 28885, 'sha256': '0869b9101867c8661dba50bb45e4208077a5c03e839e1ce01ce6e7480e2cb4ef'}]
assert config['model_references'] == expected_models
assert config['qualification_reference']['path'] == str(parent / 'QUALIFIED.json')
qualification = read(Path(config['qualification_reference']['path']), config['qualification_reference']['bytes'], config['qualification_reference']['sha256'])
assert qualification['schema'] == 'coherent-grid-model-publication-qualified-v1'
assert qualification['status'] == 'qualified_original_report_predictions_only'
assert qualification['model_references'] == expected_models and qualification['clock_activation'] is False
assert qualification['model_module_sha256'] == '7372cc30026f20df157b879e682aed94cd68980ab221f67af69b90bfb5cd28fc'
assert qualification['solver_sha256'] == 'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e'
for row in expected_models:
    model = read(Path(row['path']), row['bytes'], row['sha256'])
    assert model['schema'] == 'constrained-coherent-reported-grid-model-v1'
    assert model['status'] == 'compatible_constrained_estimated_constant_grid' and model['clock_activation'] is False

for name in ('basetemp', 'junit'):
    path = Path(manifest['scratch'][name])
    parents(path.parent)
    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'
environment = dict(os.environ)
environment.update(expected_environment)
for name in ('PYTEST_ADDOPTS', 'PYTEST_PLUGINS', 'PYTEST_DEBUG', 'PYTHONSTARTUP'):
    environment.pop(name, None)
print(json.dumps({'scope':'unchanged retained-original positive waveform case with admitted anchor CLI', 'source_freeze': FREEZE_SHA, 'expected_case_count': 1, 'argv': expected, 'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)
os.execvpe(expected[0], expected, environment)
