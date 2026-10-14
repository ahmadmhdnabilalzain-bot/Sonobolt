import json, os, pathlib, stat
root = pathlib.Path('/workspaces/djai-engine')
parent = root / '.runtime/fine-phase-original-observations'
output = parent / 'observe-9b06b22ff10f4e61a72e93d6d0d1e1c8'
for directory in [root, root / '.runtime']:
    info = directory.lstat()
    assert stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
    assert directory.resolve(strict=True) == directory
if not os.path.lexists(parent):
    parent.mkdir()
for directory in output.parents:
    info = directory.lstat()
    assert stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
    assert directory.resolve(strict=True) == directory
assert not os.path.lexists(output), 'Existing one-use observation output: refuse dispatch'
argv = [str(root / '.venv/bin/python'), '-B', str(root / 'scripts/run_guarded_check.py'),
 '--minimum-launch-mib', '1536', '--', str(root / '.venv/bin/python'), '-B',
 str(root / 'development/original-source-fine-phase-observation-design-candidate/run_observation.py'),
 '--observe', '--freeze-bytes', '6373', '--freeze-sha256',
 'f3108f03a0bac9acb3dcd200dfc216069b64ef8211aa72e98b165b904e69c09e',
 '--output', str(output)]
os.chdir(root)
environment = dict(os.environ)
environment.update(PYTHONPATH=str(root / 'src'), PYTHONDONTWRITEBYTECODE='1')
print(json.dumps({'output':str(output),'leaf_absent':True,'direct_physical_parent_chain':True,'one_use':True,'argv':argv}), flush=True)
os.execvpe(argv[0], argv, environment)
