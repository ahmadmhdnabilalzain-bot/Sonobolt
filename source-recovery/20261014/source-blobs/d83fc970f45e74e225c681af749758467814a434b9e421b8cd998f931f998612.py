import json, os, pathlib, stat

root = pathlib.Path('/workspaces/djai-engine')
manifest = json.loads((root / 'development/original-source-fine-phase-measurement-candidate/CONTROL-MANIFEST.json').read_bytes())
leaf = pathlib.Path(manifest['scratch']['path'])
assert leaf.parent == root / '.runtime/verification-workspaces'
assert root.resolve(strict=True) == root
for parent in [root, root / '.runtime']:
    info = parent.lstat()
    assert stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
    assert parent.resolve(strict=True) == parent
if not os.path.lexists(leaf.parent):
    leaf.parent.mkdir()
info = leaf.parent.lstat()
assert stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
assert leaf.parent.resolve(strict=True) == leaf.parent
assert not os.path.lexists(leaf), 'Existing one-use scratch leaf: refuse dispatch'
print(json.dumps({'scratch': str(leaf), 'leaf_absent': True, 'direct_physical_parent_chain': True, 'one_use': True, 'target_imports': False}))
