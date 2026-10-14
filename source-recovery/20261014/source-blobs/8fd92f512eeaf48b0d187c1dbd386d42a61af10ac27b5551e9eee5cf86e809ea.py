"""Inspect one freshly built code-only wheel before installation."""
import argparse
import email.parser
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('wheel_directory', type=Path)
    ap.add_argument('source_directory', type=Path)
    args = ap.parse_args()
    rows = list(args.wheel_directory.glob('*.whl'))
    if len(rows) != 1:
        raise ValueError('Exactly one new derivative wheel required.')
    path = rows[0]
    raw = path.read_bytes()
    if len(raw) > 32 * 1024**2:
        raise ValueError('Built wheel exceeds source-only admission budget.')
    provenance = json.loads((args.source_directory / 'DJAI-CODE-ONLY-PROVENANCE.json').read_bytes())
    source = {r['path']: r for r in provenance['files']}
    with zipfile.ZipFile(path) as wheel:
        names = wheel.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate wheel member.')
        if any(PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts or
               '/models/' in '/' + n or '/tests/' in '/' + n for n in names):
            raise ValueError('Excluded or escaping wheel member.')
        if sum(r.file_size for r in wheel.infolist()) > 64 * 1024**2:
            raise ValueError('Expanded wheel exceeds admission budget.')
        metadata = [n for n in names if n.endswith('.dist-info/METADATA')]
        if len(metadata) != 1:
            raise ValueError('Wheel metadata missing or ambiguous.')
        message = email.parser.BytesParser().parsebytes(wheel.read(metadata[0]))
        if message['Name'].lower() != 'madmom' or message['Version'] != '0.17.dev0+djai.dbncode1':
            raise ValueError('Built derivative identity differs.')
        notices = [n for n in names if n.endswith('/LICENSE') or n.endswith('/LICENSE.txt')]
        original_notice = (args.source_directory / 'LICENSE').read_bytes()
        if not any(wheel.read(n) == original_notice for n in notices):
            raise ValueError('Original code license not retained in built wheel.')
        for n in names:
            if n.startswith('madmom/') and n.endswith('.py'):
                if n not in source or hashlib.sha256(wheel.read(n)).hexdigest() != source[n]['sha256']:
                    raise ValueError('Wheel Python code differs from readback source: ' + n)
        compiled = [n for n in names if n.startswith('madmom/ml/hmm.') and n.endswith('.so')]
        if len(compiled) != 1:
            raise ValueError('Original compiled HMM extension not found.')
        result = {'schema': 'built-code-only-wheel-inspection-v1', 'status': 'inspected_not_installed',
                  'wheel': {'path': str(path.resolve()), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
                  'version': message['Version'], 'members': len(names),
                  'compiled_hmm_member': compiled[0], 'original_notice_retained': True,
                  'models_and_test_data_absent': True,
                  'member_rows': [{'path': n, 'bytes': len(wheel.read(n)),
                                   'sha256': hashlib.sha256(wheel.read(n)).hexdigest()}
                                  for n in sorted(names) if not n.endswith('/')]}
    with (args.wheel_directory / 'WHEEL-INSPECTION.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
    print(json.dumps({'status': result['status'], 'wheel': result['wheel']}))


if __name__ == '__main__':
    main()
