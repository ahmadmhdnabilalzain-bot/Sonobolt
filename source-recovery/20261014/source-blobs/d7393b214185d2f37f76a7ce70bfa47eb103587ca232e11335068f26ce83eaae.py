import hashlib, json, os, pathlib, stat, subprocess, sys

root = pathlib.Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and pathlib.Path.cwd() == root
qualification = root / '.runtime/constrained-coherent-grid12-actual/QUALIFIED.json'
raw = qualification.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (11030, 'f613b3825dd2078ad86e9e194588915e1cf29e960a62f2cf984cddd2391a4538')
q = json.loads(raw)
assert q['schema'] == 'constrained-coherent-grid-controls-qualified-v1'
assert q['status'] == 'qualified_actual_model_controls'
assert q['counts'] == {'passed': 12, 'failed': 0, 'errors': 0, 'skipped': 0}
assert q['clock_activation'] is False and q['merge_clearance'] is False
assert q['model_module_sha256'] == '7372cc30026f20df157b879e682aed94cd68980ab221f67af69b90bfb5cd28fc'
assert q['solver_sha256'] == 'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e'
freeze = 'development/constrained-coherent-grid-local-tempo-candidate/SOURCE-FREEZE.json'
assert q['source_freeze_reference'] == {'path': freeze, 'bytes': 70842, 'sha256': '670044de092363a8b238112e01a99a8d0ec80acea2debe8848a0c4960bb1ee82'}
historical_freeze='development/constrained-coherent-grid-local-tempo-candidate/SOURCE-FREEZE.json'
subprocess.run([str(root / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py', str(root), historical_freeze, '70842', '670044de092363a8b238112e01a99a8d0ec80acea2debe8848a0c4960bb1ee82', '380'], check=True)
base = root / '.runtime/coherent-grid-model-publications'
output = base / 'pair-a174072f74e34d1caa56f5814e9482d3'
def directories(path):
    identities = []
    for parent in [path, *path.parents]:
        s = parent.lstat()
        assert stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode)
        assert parent.resolve(strict=True) == parent
        identities.append((str(parent), s.st_dev, s.st_ino, s.st_mode))
    return identities
original = directories(base.parent)
if not os.path.lexists(base):
    base.mkdir(exist_ok=False)
assert directories(base.parent) == original
directories(base)
assert not os.path.lexists(output), 'Existing one-use publication: refuse dispatch'
environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(root / 'src'))
argv = [str(root / '.venv/bin/python'), '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', str(root / '.venv/bin/python'), '-B', 'development/constrained-coherent-grid-local-tempo-candidate/publish_historical_models.py', '--freeze-name', 'SOURCE-FREEZE.json', '--freeze-bytes', '70842', '--freeze-sha256', '670044de092363a8b238112e01a99a8d0ec80acea2debe8848a0c4960bb1ee82', '--historical-byte-admission', 'original194616-d5d-no-live-continuity', '--output', str(output)]
print(json.dumps({'qualification_sha256': hashlib.sha256(raw).hexdigest(), 'one_use_output': str(output), 'argv': argv}), flush=True)
os.execvpe(argv[0], argv, environment)
