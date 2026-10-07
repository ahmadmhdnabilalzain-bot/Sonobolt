"""Read-only checks of preserved bytes and the Git publication inventory."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    manifest = json.loads((ROOT / 'evidence/TRANSFER-MANIFEST.json').read_text(encoding='utf-8'))
    errors = []
    for record in manifest['records']:
        path = ROOT / record['tracked']
        data = path.read_bytes()
        if len(data) != record['bytes'] or hashlib.sha256(data).hexdigest() != record['sha256']:
            errors.append('preserved identity: ' + record['tracked'])
        original = ROOT / record['original']
        if original.exists() and original.read_bytes() != data:
            errors.append('original differs: ' + record['original'])
    names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    names = [name for name in names if name]
    # Compare the index bytes too: a clean working-file hash alone cannot bind a commit.
    indexed = subprocess.check_output(['git', 'ls-files', '--stage', '-z'], cwd=ROOT).decode().split('\0')
    index_records = [entry.split('\t', 1) for entry in indexed if entry]
    object_ids = [entry[0].split()[1] for entry in index_records]
    blobs = subprocess.check_output(['git', 'cat-file', '--batch'],
                                    input=('\n'.join(object_ids) + '\n').encode(), cwd=ROOT)
    cursor = 0
    for (_, name), object_id in zip(index_records, object_ids):
        header_end = blobs.index(b'\n', cursor)
        header = blobs[cursor:header_end].decode().split()
        size = int(header[2])
        start = header_end + 1
        data = blobs[start:start + size]
        if header[0] != object_id or data != (ROOT / name).read_bytes():
            errors.append('index differs from checked file: ' + name)
        cursor = start + size + 1
    forbidden = {'.venv', '.runtime', 'models', 'input', 'outputs', 'benchmarks', '__pycache__', '.pytest-tmp'}
    binary_suffixes = {'.pyc', '.wav', '.mp3', '.flac', '.ogg', '.m4a', '.mp4', '.zip', '.exe', '.dll', '.pt', '.pth', '.onnx', '.safetensors', '.pem', '.key'}
    secrets = re.compile(rb'(?:sk-[A-Za-z0-9_-]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')
    byte_count = python_count = 0
    for name in names:
        path = ROOT / name
        data = path.read_bytes()
        byte_count += len(data)
        if forbidden.intersection(path.relative_to(ROOT).parts) or path.suffix.lower() in binary_suffixes or path.name.startswith('.env'):
            errors.append('excluded path: ' + name)
        if len(data) >= 50 * 1024 * 1024:
            errors.append('oversized path: ' + name)
        if secrets.search(data):
            errors.append('credential pattern: ' + name)
        if path.suffix == '.py':
            ast.parse(data, filename=name)
            python_count += 1
    documents = ['AGENTS.md', 'PLAN.md', 'README.md', 'docs/ACTIVE-CHECKPOINT.md',
                 'docs/CLOUD-DEVELOPMENT.md', 'docs/REPOSITORY-TRANSFER.md',
                 'evidence/README.md', 'third_party/README.md']
    links = 0
    for name in documents:
        path = ROOT / name
        text = path.read_text(encoding='utf-8')
        if any(line.rstrip() != line for line in text.splitlines()) or '\ufffd' in text:
            errors.append('document whitespace/encoding: ' + name)
        for target in re.findall(r'\]\(([^)]+)\)', text):
            if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', target) or target.startswith('#'):
                continue
            links += 1
            if not (path.parent / target.split('#')[0]).exists():
                errors.append('broken local link: ' + name + ' -> ' + target)
    json.loads((ROOT / '.devcontainer/devcontainer.json').read_text(encoding='utf-8'))
    result = {'tracked_files': len(names), 'tracked_bytes': byte_count,
              'index_bytes_match_working_files': not any('index differs' in error for error in errors),
              'preserved_files': len(manifest['records']), 'python_syntax_files': python_count,
              'documents_checked': len(documents), 'local_links_checked': links,
              'errors': errors,
              'limits': 'Static syntax, explicit exclusion patterns, preservation hashes and selected documentation links only. No runtime, model, audio-quality or complete secret-detection claim.'}
    print(json.dumps(result, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
