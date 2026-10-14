import hashlib, json, os, pathlib, stat, subprocess
root = pathlib.Path('/workspaces/djai-engine')
manifest_path = root / 'development/constrained-coherent-grid-local-tempo-candidate/clock/CONTROL-MANIFEST.json'
raw = manifest_path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (12187, 'c58fb0acbb50e95fa0a51cfcafb6e83292a13f3488df2fc5d7940aa7d7a63a9d')
manifest = json.loads(raw)
assert manifest['expected_case_count'] == 12
subprocess.run([str(root / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py', str(root), 'development/constrained-coherent-grid-local-tempo-candidate/SOURCE-FREEZE.json', '70842', '670044de092363a8b238112e01a99a8d0ec80acea2debe8848a0c4960bb1ee82', '380'], check=True)
scratch = manifest['preflight']
paths = [pathlib.Path(scratch['basetemp']), pathlib.Path(scratch['junitxml'])]
assert paths[0].parent == root / '.runtime/temp'
assert paths[1].parent == root / '.runtime/cloud-reports'
for path in paths:
    for parent in path.parents:
        info = parent.lstat()
        assert stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
        assert parent.resolve(strict=True) == parent
    assert not os.path.lexists(path), 'Existing one-use output: refuse dispatch'
os.chdir(root)
environment = dict(os.environ)
environment.update(manifest['environment'])
assert environment['PYTHONDONTWRITEBYTECODE'] == '1'
assert environment['PYTHONPATH'] == '/workspaces/djai-engine/src'
print(json.dumps({'paths_absent':[str(p) for p in paths], 'direct_physical_parent_chains':True, 'one_use':True, 'argv':manifest['outer_command']}), flush=True)
os.execvpe(manifest['outer_command'][0], manifest['outer_command'], environment)
