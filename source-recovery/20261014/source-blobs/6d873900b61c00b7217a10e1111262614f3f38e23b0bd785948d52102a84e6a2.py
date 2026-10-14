"""One bounded official source-archive cache/metadata inspection, no extraction.

No source is executed. The model submodule is never requested. Archive test data
is not used or extracted; the root build plan must omit it from product contents.
"""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import urllib.request

REVISION = '27f032e8947204902c675e5e341a3faf5dc86dae'
URL = 'https://codeload.github.com/CPJKU/madmom/tar.gz/' + REVISION
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'src/djai/__init__.py').is_file())
HERE = Path(__file__).resolve().parent
CACHE = ROOT / '.runtime/madmom27f032-source-cache'


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def main():
    if CACHE.exists():
        raise ValueError('Exclusive source cache already exists; do not replay/rebase.')
    tree = subprocess.run(['gh', 'api', 'repos/CPJKU/madmom/git/trees/' + REVISION,
        '--method', 'GET', '-f', 'recursive=1'], capture_output=True, timeout=30, check=True).stdout
    value = json.loads(tree)
    if value['sha'] != REVISION or value['truncated']:
        raise ValueError('Complete fixed official Git tree required.')
    blobs = {r['path']: r for r in value['tree'] if r['type'] == 'blob'}
    submodules = [r for r in value['tree'] if r['type'] == 'commit']
    if (len(blobs) != 248 or submodules != [{'path': 'madmom/models', 'mode': '160000',
            'type': 'commit', 'sha': '7e3dc1b0cad499792767074d03c38b194b9b0a79'}]):
        raise ValueError('Fixed original tree/model-submodule metadata differs.')
    with urllib.request.urlopen(URL, timeout=30) as response:
        if response.status != 200 or not response.geturl().startswith('https://codeload.github.com/'):
            raise ValueError('Official TLS source archive required.')
        archive = response.read(16 * 1024**2 + 1)
        headers = {k: response.headers.get(k) for k in ('Content-Type', 'Content-Length', 'ETag')}
    if len(archive) > 16 * 1024**2:
        raise ValueError('Fixed source-archive budget exceeded.')
    seen, entries, total = set(), [], 0
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as reader:
        for member in reader:
            parts = PurePosixPath(member.name).parts
            if (not parts or parts[0] != 'madmom-' + REVISION or '..' in parts
                    or member.name.startswith('/') or not (member.isdir() or member.isfile())):
                raise ValueError('Unexpected archive name/type; no extraction is performed.')
            if member.isdir():
                continue
            name = PurePosixPath(*parts[1:]).as_posix()
            if name not in blobs or name in seen or member.size != blobs[name]['size']:
                raise ValueError('Archive file differs from the exact official Git tree.')
            total += member.size
            if total > 16 * 1024**2:
                raise ValueError('Fixed expanded-source budget exceeded.')
            content = reader.extractfile(member).read(member.size + 1)
            git_sha = hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()
            if len(content) != member.size or git_sha != blobs[name]['sha']:
                raise ValueError('Archive content differs from fixed Git blob identity.')
            seen.add(name)
            entries.append({'path': name, 'bytes': len(content), 'git_blob_sha1': git_sha,
                            'sha256': hashlib.sha256(content).hexdigest(),
                            'excluded_from_product_build': name.startswith(('tests/', 'docs/'))})
    if seen != set(blobs) or any(n.startswith('madmom/models/') for n in seen):
        raise ValueError('Missing source member or included separate model-submodule asset.')
    CACHE.mkdir(exist_ok=False)
    path = CACHE / ('madmom-' + REVISION + '.tar.gz')
    with path.open('xb') as stream:
        stream.write(archive)
    observation = {'schema': 'official-madmom-code-source-inspection-v1',
        'revision': REVISION, 'url': URL, 'response_headers': headers,
        'archive_reference': {'path': str(path), 'bytes': len(archive), 'sha256': hashlib.sha256(archive).hexdigest()},
        'git_tree_reference': {'bytes': len(tree), 'sha256': hashlib.sha256(tree).hexdigest()},
        'blob_count': len(entries), 'expanded_blob_bytes': total, 'model_submodules': submodules,
        'model_submodule_files_included': False, 'members': entries,
        'scope': 'No extraction, execution, install, trained weights or test-data use. Main-archive test data is excluded from product build.'}
    with (HERE / 'OFFICIAL-GIT-TREE.json').open('xb') as stream:
        stream.write(tree)
    with (HERE / 'SOURCE-ARCHIVE-OBSERVATION.json').open('xb') as stream:
        stream.write(encode(observation))
    print(json.dumps({k: observation[k] for k in ('archive_reference', 'blob_count', 'expanded_blob_bytes', 'model_submodule_files_included')}))


if __name__ == '__main__':
    main()
