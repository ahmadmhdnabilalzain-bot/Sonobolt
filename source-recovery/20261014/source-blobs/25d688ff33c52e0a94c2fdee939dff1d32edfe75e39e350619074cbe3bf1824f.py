"""Explicit isolated Audiobox pilot installation; never called by analysis."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

SOURCE_REVISION = '2618e9d451b456e9328b39495b5e6234678aa550'
MODEL_REVISION = '9b1dd8e5df9af7216e836a98974fe3b82c56ded6'
SOURCE_SHA = '9ba7f5e0bcef92974e98e89942a33da38ffe31a5bd0a04e103fe670ccab47d67'
MODEL_SHA = 'a5a3c2412649cc2384ec525ffd5180ce6c4778f43bed6108e0a1303de04d014e'
CONFIG_SHA = '0b8eabc5ced92cefed116a3aca8f1e59d2a33dc4d376b9e86dfb9c072e1d280d'
SOURCE_SIZE, MODEL_SIZE, CONFIG_SIZE = 738063, 415472992, 492
TINY_DEPENDENCIES = {
    'safetensors': ('safetensors', '0.5.3'),
    'huggingface_hub': ('huggingface-hub', '0.30.2'),
    'filelock': ('filelock', '3.16.1'),
    'fsspec': ('fsspec', '2025.3.2'),
    'packaging': ('packaging', '24.2'),
    'yaml': ('PyYAML', '6.0.2'),
    'requests': ('requests', '2.32.3'),
    'tqdm': ('tqdm', '4.67.1'),
    'typing_extensions': ('typing-extensions', '4.12.2'),
}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
    os.replace(temporary, path)


def inventory(root):
    rows = []
    for path in sorted(Path(root).rglob('*')):
        if path.is_symlink():
            raise ValueError('Symlink in installation inventory.')
        if path.is_file() and '__pycache__' not in path.parts:
            rows.append({'path': path.relative_to(root).as_posix(),
                         'bytes': path.stat().st_size, 'sha256': digest(path)})
    return rows


def environment():
    rows = sorted((distribution.metadata['Name'], distribution.version)
                  for distribution in importlib.metadata.distributions())
    return {'python': sys.version, 'executable': sys.executable,
            'prefix': sys.prefix, 'packages': rows}


def download(url, output, expected_bytes, expected_hash):
    request = urllib.request.Request(url, headers={'User-Agent': 'DJAI-bounded-pilot/1'})
    with urllib.request.urlopen(request, timeout=60) as response, output.open('xb') as stream:
        if not response.url.startswith('https://'):
            raise ValueError('Model/source redirect is not HTTPS.')
        count, sha = 0, hashlib.sha256()
        while block := response.read(1024 * 1024):
            count += len(block)
            if count > expected_bytes:
                raise ValueError('Download exceeded its exact declared size.')
            sha.update(block)
            stream.write(block)
    if count != expected_bytes or sha.hexdigest() != expected_hash:
        raise ValueError('Downloaded bytes do not match pinned size/SHA-256.')


def extract_source(archive_path, destination):
    expected_prefix = 'audiobox-aesthetics-' + SOURCE_REVISION + '/'
    with zipfile.ZipFile(archive_path) as archive:
        entries = archive.infolist()
        if len(entries) > 256 or sum(entry.file_size for entry in entries) > 16 * 1024**2:
            raise ValueError('Source archive exceeds bounds.')
        seen = set()
        for entry in entries:
            if not entry.filename.startswith(expected_prefix):
                raise ValueError('Unexpected source archive root.')
            relative = entry.filename[len(expected_prefix):]
            if not relative:
                continue
            if relative in seen or '\\' in relative or any(p in ('.', '..') for p in relative.split('/')):
                raise ValueError('Duplicate or unsafe source archive path.')
            seen.add(relative)
            if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Source archive symlink.')
            target = destination / relative
            if not target.resolve().is_relative_to(destination.resolve()):
                raise ValueError('Source archive path escapes owned destination.')
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as original, target.open('xb') as output:
                    shutil.copyfileobj(original, output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--destination', required=True)
    args = parser.parse_args()
    if sys.platform != 'linux':
        raise ValueError('This installer is for the authorized cloud Linux machine.')
    root = Path(args.destination).resolve()
    if root == Path('/tmp') or not root.is_relative_to('/tmp'):
        raise ValueError('Pilot installation must be a dedicated /tmp child.')
    if root.exists():
        raise ValueError('Use a fresh owned installation directory; no overwrite/reinstall.')
    root.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root.parent).free < 1536 * 1024**2:
        raise ValueError('At least 1.5 GiB free scratch storage is required.')
    for module in ('torch', 'torchaudio', 'numpy', 'soundfile', 'psutil'):
        if importlib.util.find_spec(module) is None:
            raise ValueError('Required existing runtime is absent: ' + module)
    before = environment()
    # Never pip-install into the existing environment or upgrade Torch.
    root.mkdir()
    atomic_json(root / 'BASE-ENVIRONMENT-BEFORE.json', before)
    target = root / 'tiny-dependencies'
    target.mkdir()
    missing = [f'{package}=={version}' for module, (package, version) in TINY_DEPENDENCIES.items()
               if importlib.util.find_spec(module) is None]
    if missing:
        completed = subprocess.run(
            [sys.executable, '-m', 'pip', 'install', '--target', str(target), '--no-deps',
             '--only-binary=:all:', '--no-cache-dir', '--disable-pip-version-check', *missing],
            capture_output=True, text=True, timeout=240, check=False)
        (root / 'DEPENDENCY-INSTALL.log').write_text(completed.stdout + completed.stderr, encoding='utf-8')
        if completed.returncode:
            raise ValueError('Isolated explicit dependency installation failed; inspect local log.')
    after = environment()
    atomic_json(root / 'BASE-ENVIRONMENT-AFTER.json', after)
    if before != after:
        raise ValueError('Existing Python environment changed during isolated installation.')
    source_archive = root / 'source.zip'
    download('https://codeload.github.com/facebookresearch/audiobox-aesthetics/zip/' + SOURCE_REVISION,
             source_archive, SOURCE_SIZE, SOURCE_SHA)
    upstream = root / 'upstream'
    upstream.mkdir()
    extract_source(source_archive, upstream)
    model_root = root / 'model'
    model_root.mkdir()
    model_base = 'https://huggingface.co/facebook/audiobox-aesthetics/resolve/' + MODEL_REVISION + '/'
    download(model_base + 'model.safetensors', model_root / 'model.safetensors', MODEL_SIZE, MODEL_SHA)
    download(model_base + 'config.json', model_root / 'config.json', CONFIG_SIZE, CONFIG_SHA)
    shutil.copyfile(upstream / 'LICENSE', root / 'LICENSE-CC-BY-4.0.txt')
    (root / 'ATTRIBUTION.txt').write_text(
        'Meta Audiobox Aesthetics, Meta Platforms, Inc. and affiliates.\n'
        'Source: https://github.com/facebookresearch/audiobox-aesthetics\n'
        'Weights: https://huggingface.co/facebook/audiobox-aesthetics\n'
        'CC-BY 4.0; incorporated Microsoft WavLM portions retain upstream MIT notices.\n'
        'DJAI supplies a separate offline diagnostic loader; upstream model is unchanged.\n', encoding='utf-8')
    # Check imports without executing model construction or audio inference.
    probe = ('import sys; sys.path[:0]=sys.argv[1:3]; '
             'import torch,torchaudio,numpy,soundfile,psutil,safetensors,huggingface_hub; '
             'from audiobox_aesthetics.model.aes import AesMultiOutput; '
             'assert torch.__version__.split("+")[0]=="2.8.0"; '
             'assert torchaudio.__version__.split("+")[0]=="2.8.0"; '
             'print("isolated import check passed")')
    checked = subprocess.run([sys.executable, '-c', probe, str(target), str(upstream / 'src')],
                             capture_output=True, text=True, timeout=60, check=False,
                             env=dict(os.environ, HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1',
                                      PYTHONDONTWRITEBYTECODE='1'))
    (root / 'IMPORT-CHECK.log').write_text(checked.stdout + checked.stderr, encoding='utf-8')
    if checked.returncode:
        raise ValueError('Isolated package import/runtime check failed.')
    rows = inventory(root)
    atomic_json(root / 'INSTALLATION.json', {
        'status': 'installed_for_diagnostic_pilot', 'source_revision': SOURCE_REVISION,
        'model_revision': MODEL_REVISION, 'root': str(root),
        'source_archive_sha256': SOURCE_SHA, 'model_sha256': MODEL_SHA, 'config_sha256': CONFIG_SHA,
        'tiny_dependencies_requested': missing, 'base_environment_unchanged': True,
        'files': rows, 'installer_sha256': digest(__file__),
        'licence': 'CC-BY-4.0; incorporated upstream MIT notices retained',
        'professional_qualified': False, 'inference_executed': False})
    print(json.dumps({'status': 'installed_for_diagnostic_pilot', 'root': str(root),
                      'manifest_sha256': digest(root / 'INSTALLATION.json')}))


if __name__ == '__main__':
    main()
