import hashlib, json, os, pathlib, stat, subprocess, sys

root = pathlib.Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and pathlib.Path.cwd() == root
qualification = root / '.runtime/coherent-grid8-controls-actual/QUALIFIED.json'
raw = qualification.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (10778, '31d7a0a569dfdc1ad3ce80b0b5c2b906cf56dd3f717560be9847fa7158e83c0d')
q = json.loads(raw)
assert q['schema'] == 'coherent-grid-controls-qualified-v1'
assert q['status'] == 'qualified_actual_model_controls'
assert q['counts'] == {'passed': 8, 'failed': 0, 'errors': 0, 'skipped': 0}
assert q['clock_activation'] is False and q['merge_clearance'] is False
assert q['model_module_sha256'] == '2e49f8ff162464406b2b48e4d42758589d2d3c09e11df0293d69f58e378e353b'
assert q['solver_sha256'] == 'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e'
freeze = 'development/coherent-grid-local-tempo-candidate/SOURCE-SUCCESSOR-FREEZE.json'
assert q['source_freeze_reference'] == {'path': freeze, 'bytes': 67659, 'sha256': 'e588e667e569d67033dfa0c1933bcdf005e009adb8bb2fba63bc36908081c5ee'}
subprocess.run([str(root / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py', str(root), freeze, '67659', 'e588e667e569d67033dfa0c1933bcdf005e009adb8bb2fba63bc36908081c5ee', '357'], check=True)
base = root / '.runtime/coherent-grid-model-publications'
output = base / 'pair-0755b6ab8d294ebebcabce5e3a5dca15'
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
argv = [str(root / '.venv/bin/python'), '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', str(root / '.venv/bin/python'), '-B', 'development/coherent-grid-local-tempo-candidate/publish_models.py', '--freeze-name', 'SOURCE-SUCCESSOR-FREEZE.json', '--freeze-bytes', '67659', '--freeze-sha256', 'e588e667e569d67033dfa0c1933bcdf005e009adb8bb2fba63bc36908081c5ee', '--output', str(output)]
print(json.dumps({'qualification_sha256': hashlib.sha256(raw).hexdigest(), 'one_use_output': str(output), 'argv': argv}), flush=True)
os.execvpe(argv[0], argv, environment)
