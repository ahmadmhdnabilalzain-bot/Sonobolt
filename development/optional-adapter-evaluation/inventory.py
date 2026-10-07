"""Offline asset/package inventory; does not import model runtimes or install anything."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

ASSETS = {
    'notes': ('basic-pitch', {
        'nmp.onnx': (230444, '2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec')}),
    'sound_candidates': ('panns-cnn6', {
        'checkpoint.pth': (23698321, '8a17541944f2623a2a0164e072ac2f915dcedca99968083cc44bfbc7eb682275'),
        'labels.csv': (14675, 'cdd1049833c4b86127c2773ac0d14a2754b6a6d0d1798002ed5c66e699708429'),
        'ontology.json': (342780, '9c685f4403eecc3ca9be37fd7285cf212feaaea6ff7229d3e7ca89e0d1f2d15d')}),
    'lyrics': ('whisper-base', {
        'base.pt': (145262807, 'ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e')}),
}
PROFILES = {'notes': ('notes',), 'notes-sound': ('sound_candidates', 'notes'),
            'notes-sound-lyrics': ('sound_candidates', 'lyrics', 'notes')}
PACKAGES = ('numpy', 'scipy', 'librosa', 'soundfile', 'psutil', 'onnxruntime',
            'soxr', 'torch', 'torchaudio', 'openai-whisper', 'tiktoken')


def sha256(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            value.update(block)
    return value.hexdigest()


def inspect(root, profile, *, hash_assets=False):
    root = Path(root).resolve()
    result = {'profile': profile, 'hash_assets_requested': hash_assets,
              'assets': [], 'packages': {}, 'network_used': False,
              'license_review': 'Retained acquisition manifests are evidence; transfer rights remain separately reviewed.'}
    for package in PACKAGES:
        try:
            result['packages'][package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            result['packages'][package] = None
    for branch in PROFILES[profile]:
        directory, assets = ASSETS[branch]
        model = root/'models'/directory
        manifest_path = model/'manifest.json'
        row = {'branch': branch, 'directory': directory, 'status': 'missing', 'files': []}
        result['assets'].append(row)
        try:
            if manifest_path.is_symlink() or not manifest_path.is_file() or manifest_path.stat().st_size > 1024**2:
                raise ValueError('Missing or invalid acquisition manifest')
            payload = manifest_path.read_bytes()
            manifest = json.loads(payload.decode('utf-8'))
            if not isinstance(manifest, dict):
                raise ValueError('Acquisition manifest must be a JSON object')
            row['manifest_sha256'] = hashlib.sha256(payload).hexdigest()
            row['manifest'] = manifest
            for name, (size, expected) in assets.items():
                path = model/name
                if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(model.resolve()):
                    raise ValueError('Asset unavailable or outside model directory: '+name)
                if path.stat().st_size != size:
                    raise ValueError('Asset size differs: '+name)
                declared = manifest.get('assets', {}).get(name, manifest)
                if declared.get('sha256') != expected:
                    raise ValueError('Manifest asset identity differs: '+name)
                observed = sha256(path) if hash_assets else None
                if hash_assets and observed != expected:
                    raise ValueError('Actual asset SHA-256 differs: '+name)
                row['files'].append({'path': str(path.resolve()), 'bytes': size,
                                     'expected_sha256': expected, 'observed_sha256': observed})
            row['status'] = 'verified_bytes' if hash_assets else 'present_bytes_unverified'
        except (ValueError, OSError, KeyError, TypeError, UnicodeError) as error:
            row.update(status='unavailable_or_invalid', error=str(error))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--profile', choices=PROFILES, default='notes')
    parser.add_argument('--hash-assets', action='store_true', help='Read and verify existing bytes; never acquire assets')
    args = parser.parse_args()
    result = inspect(args.project_root, args.profile, hash_assets=args.hash_assets)
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    return 0 if all(row['status'] in ('verified_bytes', 'present_bytes_unverified') for row in result['assets']) else 2


if __name__ == '__main__':
    raise SystemExit(main())
