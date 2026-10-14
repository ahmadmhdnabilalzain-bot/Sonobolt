import hashlib, json, os, pathlib, stat
root = pathlib.Path('/workspaces/djai-engine')
manifest_path = root / 'development/coherent-grid-local-tempo-candidate/clock/CONTROL-MANIFEST.json'
raw = manifest_path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (8202, '0a481e6085aa6a4b461815679e0d9652523597b85e07da7aa89ec4706ccbf0c9')
manifest = json.loads(raw)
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
