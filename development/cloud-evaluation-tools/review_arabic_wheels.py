"""Inspect exact pip-plan wheels without importing or installing them."""
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLAN_SHA = '8172f4ad5288b6163ac9d619d0c8f0195d9479b8530a1add38ae67305bec648b'


def main():
    plan_raw = (ROOT / '.runtime/cloud-reports/arabic-comparison-pip-plan.json').read_bytes()
    if hashlib.sha256(plan_raw).hexdigest() != PLAN_SHA:
        raise ValueError('Original reviewed pip plan changed.')
    plan = json.loads(plan_raw)
    folder = ROOT / '.runtime/arabic-comparison-wheelhouse'
    records = []
    for item in plan['install']:
        info = item['download_info']
        url = urlsplit(info['url'])
        if url.scheme != 'https' or url.hostname != 'files.pythonhosted.org':
            raise ValueError('Unexpected wheel origin.')
        path = folder / Path(url.path).name
        if path.is_symlink() or path.resolve() != path.absolute():
            raise ValueError('Wheel path is aliased.')
        original = path.stat()
        sha = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                sha.update(block)
        if sha.hexdigest() != info['archive_info']['hashes']['sha256']:
            raise ValueError('Original wheel hash mismatch.')
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            metadata = [member for member in members if member.filename.endswith('.dist-info/METADATA')]
            if len(metadata) != 1 or metadata[0].file_size > 1024 * 1024:
                raise ValueError('Wheel metadata geometry differs.')
            headers = BytesParser().parsebytes(archive.read(metadata[0]))
            if (headers['Version'] != item['metadata']['version']
                    or headers['Name'].lower().replace('_', '-') != item['metadata']['name'].lower().replace('_', '-')):
                raise ValueError('Wheel package metadata differs from pip plan.')
            notices = []
            for member in members:
                name = member.filename.lower()
                if 'license' in Path(name).name or 'notice' in Path(name).name:
                    if member.file_size > 1024 * 1024:
                        raise ValueError('Wheel notice exceeds review bound.')
                    raw = archive.read(member)
                    notices.append({'path': member.filename, 'bytes': len(raw),
                                    'sha256': hashlib.sha256(raw).hexdigest(),
                                    'first_line': next((line for line in raw.decode('utf-8', errors='replace').splitlines() if line.strip()), '')})
            declarations = [value for value in headers.get_all('Classifier', []) if value.startswith('License')]
            if not notices and not (headers['License'] or headers['License-Expression'] or declarations):
                raise ValueError('Wheel has no license declaration or notice: ' + headers['Name'])
        current = path.stat()
        if any(getattr(original, field) != getattr(current, field)
               for field in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')):
            raise ValueError('Wheel changed during review.')
        records.append({'name': headers['Name'], 'version': headers['Version'], 'path': str(path),
                        'bytes': original.st_size, 'sha256': sha.hexdigest(),
                        'license': headers['License'], 'license_expression': headers['License-Expression'],
                        'license_classifiers': declarations,
                        'retained_notice_available': bool(notices),
                        'notices': notices})
    if {path.name for path in folder.iterdir()} != {Path(row['path']).name for row in records}:
        raise ValueError('Wheelhouse differs from exact reviewed install set.')
    output = ROOT / '.runtime/cloud-reports/arabic-comparison-wheel-review.json'
    with output.open('x', encoding='utf-8') as stream:
        json.dump({'status': 'reviewed_original_wheels_not_installed', 'plan_sha256': PLAN_SHA,
                   'packages': records}, stream, indent=2)
    print(str(output))


if __name__ == '__main__':
    main()
