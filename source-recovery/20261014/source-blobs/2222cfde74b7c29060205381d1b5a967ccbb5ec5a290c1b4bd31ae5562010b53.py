import hashlib, json, os, pathlib, stat
root = pathlib.Path('/workspaces/djai-engine')
manifest_path = root / 'development/spectral-excess-location-candidate/MANIFEST.json'
raw = manifest_path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (4700, '9f3676cb0e8e5febc3995934164c65d0dcd6978b0d43689247b81dcc4d7719c9')
manifest = json.loads(raw)
scratch = manifest['one_use_preflight']
paths = [pathlib.Path(scratch['basetemp']), pathlib.Path(scratch['junitxml'])]
assert paths[0].parent == root / '.runtime/verification-workspaces'
assert paths[1].parent == root / '.runtime/verification'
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
print(json.dumps({'paths_absent':[str(p) for p in paths], 'direct_physical_parent_chains':True, 'one_use':True, 'argv':manifest['outer_command']}), flush=True)
os.execvpe(manifest['outer_command'][0], manifest['outer_command'], environment)
