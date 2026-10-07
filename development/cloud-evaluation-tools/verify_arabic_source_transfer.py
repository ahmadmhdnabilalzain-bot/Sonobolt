"""Read-only verification of the fixed preregistered Arabic transfer."""
import hashlib
import json
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    'development/arabic-backend-comparison-candidate/SOURCE-INVENTORY.json':
        (6615, 'c8bb860d439dd3776972870dc4a49232b58f18c00d31393a0bbec6c6f9fbdbed'),
    'development/arabic-backend-comparison-candidate/REFERENCE-FREEZE.json':
        (9685, '0ed11046e44b19f27e8efc8c93bd4154578d90abeebdf56e2b6092001ad57106'),
}


def read(relative, size, sha):
    path = ROOT / relative
    if not path.is_relative_to(ROOT) or '..' in Path(relative).parts:
        raise ValueError('Transfer path escaped the owned project.')
    for parent in [path, *path.parents]:
        stamp = parent.lstat()
        if stat.S_ISLNK(stamp.st_mode) or getattr(stamp, 'st_file_attributes', 0) & 1024:
            raise ValueError('Alias in transfer authority.')
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size != size:
        raise ValueError('Transfer size/type differs: ' + relative)
    raw = path.read_bytes()
    after = path.stat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if (any(getattr(before, key) != getattr(after, key) for key in fields)
            or hashlib.sha256(raw).hexdigest() != sha):
        raise ValueError('Transfer original differs: ' + relative)
    return raw


def main():
    originals = {relative: read(relative, *identity) for relative, identity in PINS.items()}
    inventory = json.loads(originals[next(iter(PINS))])
    freeze = json.loads(originals[list(PINS)[1]])
    entries = [inventory['acquisition_receipt'], *inventory['publisher_metadata'], *inventory['sources']]
    expected_folder = {entry['path'] for entry in entries}
    if len(entries) != 14 or len(expected_folder) != 14:
        raise ValueError('Reference transfer allowlist differs from its exact 14 files.')
    if sys.argv[1:] == ['--stage']:
        stage = ROOT / '.runtime/arabic-source-transfer-stage/arabic-backend-comparison-reference'
        stage.mkdir(parents=True, exist_ok=False)
        for entry in entries:
            raw = read(entry['path'], entry['bytes'], entry['sha256'])
            if Path(entry['path']).parent.as_posix() != '.runtime/arabic-backend-comparison-reference':
                raise ValueError('Unexpected source folder.')
            with (stage / Path(entry['path']).name).open('xb') as output:
                output.write(raw)
        if {p.name for p in stage.iterdir()} != {Path(p).name for p in expected_folder}:
            raise ValueError('Staged allowlist differs.')
    elif sys.argv[1:]:
        raise ValueError('Unsupported transfer operation.')
    entries += [dict(identity, path=relative) for relative, identity in freeze['reference_authorities'].items()]
    identities = dict(PINS)
    for entry in entries:
        identity = (entry['bytes'], entry['sha256'])
        relative = entry['path']
        if relative in identities and identities[relative] != identity:
            raise ValueError('Conflicting transfer authority.')
        read(relative, *identity)
        identities[relative] = identity
    for relative, identity in identities.items():
        read(relative, *identity)
    print(json.dumps({'status': 'verified_original_transfer_only', 'files': len(identities),
                      'reference_folder_files': 14, 'audio_bytes': inventory['total_audio_bytes'],
                      'inference_performed': False}, sort_keys=True))


if __name__ == '__main__':
    main()
