"""Fixed official wheel/source inspection only; never imports or installs them."""
import ast
import hashlib
import io
import json
from pathlib import Path
import tarfile
import time
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
PREP = HERE.parent
ROOT = next(p for p in HERE.parents if (p / 'src/djai/__init__.py').is_file())
PROPOSAL_SHA = 'c73ead5fcf2d4b19c768fd40ca614725e2afd3c2483a1b4e1688a55fbfc53570'
ARCHIVE_SHA = '9ed8d684642891cb51b78231ee6226143f5d45aee5dcfc3ba7cfeb7c97ab8900'
REVISION = '27f032e8947204902c675e5e341a3faf5dc86dae'


def main():
    started = time.monotonic()
    proposal_raw = (PREP / 'MISSING-DEPENDENCY-PROPOSAL.json').read_bytes()
    if hashlib.sha256(proposal_raw).hexdigest() != PROPOSAL_SHA:
        raise ValueError('Original four-wheel proposal changed.')
    proposal = json.loads(proposal_raw)
    cache = ROOT / '.runtime' / 'madmom-fixed-build-wheels'
    if cache.exists() and (cache.is_symlink() or cache.resolve() != cache):
        raise ValueError('Original inspection cache required.')
    cache.mkdir(exist_ok=True)
    observations = []
    for package in proposal['packages']:
        wheel = package['wheel']
        if not wheel['url'].startswith('https://files.pythonhosted.org/packages/'):
            raise ValueError('Fixed official wheel endpoint required.')
        remaining = 120 - (time.monotonic() - started)
        if remaining <= 0:
            raise ValueError('Whole inspection acquisition deadline expired.')
        target = cache / wheel['filename']
        if target.exists():
            if target.is_symlink() or target.resolve() != target or target.stat().st_nlink != 1:
                raise ValueError('Original cached wheel required.')
            with target.open('rb') as stream:
                raw = stream.read(wheel['size'] + 1)
        else:
            with urllib.request.urlopen(wheel['url'], timeout=min(30, remaining)) as response:
                if response.status != 200 or response.geturl() != wheel['url']:
                    raise ValueError('Original direct HTTPS artifact required.')
                raw = response.read(wheel['size'] + 1)
            with target.open('xb') as stream:
                stream.write(raw)
        if (len(raw), hashlib.sha256(raw).hexdigest()) != (wheel['size'], wheel['digests']['sha256']):
            raise ValueError('Original exact wheel bytes required.')
        if target.read_bytes() != raw:
            raise ValueError('Cached wheel differs from acquired bytes.')
        notices, members = [], []
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if sum(i.file_size for i in archive.infolist()) > 32 * 1024**2:
                raise ValueError('Unexpected expanded wheel size.')
            for item in archive.infolist():
                if item.is_dir():
                    continue
                data = archive.read(item)
                row = {'path': item.filename, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                members.append(row)
                name = Path(item.filename).name.lower()
                if any(term in name for term in ('license', 'licence', 'notice', 'copying')):
                    notice_path = HERE / (wheel['filename'] + '-' + item.filename.replace('/', '_') + '.txt')
                    with notice_path.open('xb') as stream:
                        stream.write(data)
                    notices.append({**row, 'retained_notice': notice_path.name})
            metadata_names = [n for n in archive.namelist() if n.endswith('.dist-info/METADATA')]
            if len(metadata_names) != 1:
                raise ValueError('Single distribution metadata required.')
            metadata = archive.read(metadata_names[0]).decode('utf-8')
        observations.append({'project': package['project'], 'version': package['version'],
            'reference': {'path': target.relative_to(ROOT).as_posix(), 'bytes': len(raw),
                'sha256': hashlib.sha256(raw).hexdigest()}, 'official_url': wheel['url'],
            'metadata_headers': [line for line in metadata.split('\n\n', 1)[0].splitlines()
                if line.startswith(('Name:', 'Version:', 'Requires-Python:', 'Requires-Dist:', 'License:', 'License-Expression:'))],
            'license_notices': notices, 'embedded_license_notices_present': bool(notices), 'member_count': len(members),
            'member_inventory_sha256': hashlib.sha256(json.dumps(members, sort_keys=True).encode()).hexdigest(),
            'target_import_or_install': False})
    source = ROOT / '.runtime/madmom27f032-source-cache' / ('madmom-' + REVISION + '.tar.gz')
    raw = source.read_bytes()
    if len(raw) != 2469298 or hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA:
        raise ValueError('Original source archive changed.')
    source_checks = []
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        for name in ('madmom/__init__.py', 'madmom/features/downbeats.py', 'madmom/features/beats.py', 'madmom/ml/__init__.py', 'madmom/ml/hmm.pyx'):
            data = archive.extractfile('madmom-' + REVISION + '/' + name).read()
            if name.endswith('.py'):
                tree = ast.parse(data)
                parents = {}
                for node in ast.walk(tree):
                    for child in ast.iter_child_nodes(node):
                        parents[child] = node
                imports = []
                for node in ast.walk(tree):
                    if isinstance(node, (ast.Import, ast.ImportFrom)):
                        statement = ast.get_source_segment(data.decode(), node)
                        if 'models' in statement:
                            cursor, context = node, []
                            while cursor in parents:
                                cursor = parents[cursor]
                                if isinstance(cursor, (ast.FunctionDef, ast.ClassDef)):
                                    context.append(cursor.name)
                            imports.append({'line': node.lineno, 'statement': statement, 'enclosing_definitions': context})
            else:
                imports = []
            source_checks.append({'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'model_imports': imports})
    record = {'schema': 'fixed-madmom-wheel-and-model-import-inspection-v1',
        'status': 'artifacts_cached_and_source_inspected_not_built_installed_or_imported',
        'packages': observations, 'source_checks': source_checks,
        'notice_limit': 'Absent embedded notices require separate official version-matched license recovery before install.',
        'elapsed_seconds': time.monotonic() - started,
        'limits': ['No package/module execution, installation, build or model asset acquisition.',
            'Static DBN source review does not establish compiled ABI/import compatibility.']}
    with (HERE / 'OBSERVATION.json').open('xb') as stream:
        stream.write((json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps({'status': record['status'], 'packages': len(observations), 'source_checks': source_checks}))


if __name__ == '__main__':
    main()
