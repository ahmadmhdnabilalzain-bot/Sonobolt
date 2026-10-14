"""Independent readback before building: no package import or compilation."""
import argparse
import hashlib
import json
from pathlib import Path
import stat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('directory', type=Path)
    args = ap.parse_args()
    root = args.directory.resolve()
    provenance = root / 'DJAI-CODE-ONLY-PROVENANCE.json'
    value = json.loads(provenance.read_bytes())
    if value['publisher_revision'] != '27f032e8947204902c675e5e341a3faf5dc86dae':
        raise ValueError('Wrong fixed publisher revision.')
    if value['package_version'] != '0.17.dev0+djai.dbncode1':
        raise ValueError('Wrong declared code-only package version.')
    expected = {r['path']: r for r in value['files']}
    before = {}
    for name, row in expected.items():
        path = root / name
        path.relative_to(root)
        s = path.lstat()
        if path.is_symlink() or not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
            raise ValueError('Nonregular written source: ' + name)
        raw = path.read_bytes()
        if (len(raw), hashlib.sha256(raw).hexdigest()) != (row['bytes'], row['sha256']):
            raise ValueError('Written source buffer differs: ' + name)
        before[name] = (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    actual = sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file())
    if actual != sorted([*expected, 'DJAI-CODE-ONLY-PROVENANCE.json']):
        raise ValueError('Written source membership differs.')
    if (root / 'madmom/models').exists() or (root / 'tests').exists():
        raise ValueError('Excluded model/test material found.')
    if sorted(r['path'] for r in value['packaging_patches']) != ['madmom/__init__.py', 'setup.py']:
        raise ValueError('Packaging patch scope differs.')
    for name, proof in before.items():
        s = (root / name).lstat()
        after = (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if after != proof:
            raise ValueError('Written source changed during independent scan.')
    print(json.dumps({'schema': 'independent-written-code-tree-readback-v1',
                      'status': 'exact_written_members_verified', 'members': len(expected),
                      'provenance_sha256': hashlib.sha256(provenance.read_bytes()).hexdigest(),
                      'models_and_test_data_absent': True}))


if __name__ == '__main__':
    main()
