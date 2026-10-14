"""Build a narrow original-preserving two-file cloud installer, stdlib only."""
import ast
import hashlib
import json
from pathlib import Path

root = Path(r'C:\Users\Opera\Projects\DJAI')
prior = (root / '.runtime/prepared-entry568-cloud-installation-preparation/install_once.py').read_text()
tree = ast.parse(prior)
names = ['require', 'encoded', 'identity', 'fields', 'ancestry', 'hold', 'relative', 'decode', 'row_shape', 'reprove', 'owned_write', 'remove_owned']
helpers = '\n\n'.join(ast.get_source_segment(prior, node) for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names)
assert len([node for node in ast.parse(helpers).body if isinstance(node, ast.FunctionDef)]) == 12
header = '''"""Root-only bounded two-file successor install after original TEST9 qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
ROOT = Path('/workspaces/djai-engine')
MAX_LEAF = 16*1024**2
'''
main = '''
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-bytes', type=int, required=True)
    parser.add_argument('--self-sha256', required=True)
    args = parser.parse_args()
    require(Path.cwd() == ROOT and ROOT.resolve(strict=True) == ROOT, 'Exact root required.')
    self_path = Path(__file__).absolute()
    require(self_path == ROOT/'.runtime/install_public_harness_scoped_once.py', 'Exact operator path required.')
    held = {self_path: hold(self_path, (args.self_bytes, args.self_sha256))}
    specs = [
      ('scripts/verify_autonomous_mix.py', 28572, '7359bf5078aab815a89871d4a8b76d68bee6d30536b183eb16afcd400e308ac9',
       '.runtime/public-harness-scoped-payload/verify_autonomous_mix.py', 29209, '6a22100f053b57bd451bc4e2b3b8df5a31bbbb1678d8d637b7cd5e82bcdca152'),
      ('development/technique-integration-candidate/harness.py', 8521, '9fb4fa70ae10f01db6a2af6c2e1769414bb23277643cfcf3ebdcb9ca31182192',
       '.runtime/public-harness-scoped-payload/harness.py', 9187, '45acd5952e9b58131ab29b56fe6b3f9af9baec37cce7f4fb688fccecb36e7acd')]
    inventory = {}
    for directory in ('src/djai', 'tests'):
        for path in sorted((ROOT/directory).glob('*.py')):
            inventory[path] = hold(path)
    held.update(inventory)
    materials = []
    for target, size, digest, payload, newsize, newdigest in specs:
        target = relative(ROOT, target)
        payload = relative(ROOT, payload)
        before = hold(target, (size, digest))
        after = hold(payload, (newsize, newdigest))
        held[target] = before
        held[payload] = after
        materials.append((target, before, after))
    base = ROOT/'.runtime/public-harness-scoped-install-6ef4189785ea4ba5994eb1d01a6ce4a5'
    require(not os.path.lexists(base), 'One-use installation exists.')
    parent_proof = ancestry(base)
    base.mkdir()
    require(ancestry(base) == parent_proof and base.resolve(strict=True) == base, 'Installer root changed.')
    root_stat = base.lstat()
    root_owner = (root_stat.st_dev, root_stat.st_ino, root_stat.st_mode)
    replacements = {}
    records = []
    def final_proof():
        require((base.lstat().st_dev, base.lstat().st_ino, base.lstat().st_mode) == root_owner
                and ancestry(base) == parent_proof, 'Installation original directory changed.')
        for directory in ('src/djai', 'tests'):
            require(set((ROOT/directory).glob('*.py')) == {path for path in inventory if path.parent == ROOT/directory}, 'Canonical membership changed.')
        reprove(held, replacements)
    try:
        for index, (target, before, after) in enumerate(materials):
            backup = base/('original-'+str(index)+'.py')
            backup_proof = owned_write(backup, before[0], ancestry(backup))
            held[backup] = backup_proof
            stage = target.parent/('.djai-scoped-successor-6ef4189785ea4ba5994eb1d01a6ce4a5-'+str(index)+'.tmp')
            stage_proof = owned_write(stage, after[0], ancestry(stage))
            held[stage] = stage_proof
            records.append({'target': str(target), 'before': {'bytes': len(before[0]), 'sha256': identity(before[0])[1], 'owner': before[1], 'parents': before[2]},
                'after': {'bytes': len(after[0]), 'sha256': identity(after[0])[1]}, 'backup': str(backup), 'backup_owner': backup_proof[1],
                'stage': str(stage), 'stage_owner': stage_proof[1]})
        final_proof()
        for index, (target, before, after) in enumerate(materials):
            stage = Path(records[index]['stage'])
            proof = held[stage]
            final_proof()
            stage.replace(target)
            del held[stage]
            installed = hold(target, identity(after[0]))
            require(installed[1][:6] == proof[1][:6] and installed[2] == before[2], 'Installed leaf differs from owned stage.')
            replacements[target] = installed
            records[index]['installed_owner'] = installed[1]
            final_proof()
        receipt = {'status': 'installed_exact_two_source_successors_not_execution', 'entries': records,
            'original_backups_retained': True, 'canonical_source_test_membership_unchanged': True,
            'canonical_source_test_bytes_unchanged': True, 'activation': False, 'merge_clearance': False}
        result = base/'INSTALLED.json'
        result_proof = owned_write(result, encoded(receipt), ancestry(result))
        held[result] = result_proof
        final_proof()
        print(json.dumps({'receipt': str(result), 'bytes': len(result_proof[0]), 'sha256': identity(result_proof[0])[1], 'status': receipt['status']}))
    except BaseException:
        # Preserve backups and any published successor. Never restore or remove
        # a foreign leaf, and never label a partial installation complete.
        raise

if __name__ == '__main__':
    main()
'''
body = (header + '\n' + helpers + '\n' + main).encode()
ast.parse(body)
path = root / '.runtime/install_public_harness_scoped_once.py'
with path.open('xb') as stream:
    stream.write(body)
print(json.dumps({'path': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(), 'inherited_helpers': names}))
