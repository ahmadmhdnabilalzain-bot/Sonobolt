"""Acquire only the seventeen wheel URLs/hashes in one fixed reviewed pip report.

No target package imports, archive execution, installation, or dependency resolution.
"""
import base64
import csv
import email
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / '.runtime/structure-modern-wheelhouse'
NOTICES = ROOT / 'third_party/structure-runtime-dependencies'
PLAN = ROOT / '.runtime/cloud-reports/structure-modern-plan.json'
PLAN_SHA = '093db59af2f64b12646e0e57129f96ed84cbd0651bcaa69bc6062b133a31e4b4'
MAX_WHEEL = 64 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
NATIVE_ALLOWED = {'matplotlib', 'contourpy', 'fonttools', 'kiwisolver', 'pillow'}
FIXED = {'all-in-one-infer':'3.1.0','hydra-core':'1.3.2','omegaconf':'2.3.0',
         'antlr4-python3-runtime':'4.9.3','demucs-infer':'4.2.2','madmom-infer':'0.2.0'}


def normalize(value):
    return re.sub(r'[-_.]+', '-', value).lower()


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(65536), b''):
            h.update(block)
    return h.hexdigest()


def bounded(path, maximum):
    with path.open('rb') as handle:
        data = handle.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError('Bound exceeded: ' + str(path))
    return data


def new_bytes(path, data):
    if path.is_symlink():
        raise ValueError('Linked destination')
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if bounded(path, len(data)) != data:
            raise ValueError('Existing owned artifact differs: ' + str(path))
        return
    with path.open('xb') as handle:
        handle.write(data)


def acquire(row, total):
    url = row['download_info']['url']
    expected = row['download_info']['archive_info']['hashes']['sha256']
    parsed = urlparse(url)
    filename = PurePosixPath(parsed.path).name
    if not filename.endswith('.whl') or not re.fullmatch(r'[a-zA-Z0-9_.-]+', filename):
        raise ValueError('Invalid wheel filename')
    target = DEST / filename
    name = normalize(row['metadata']['name'])
    reused = name in {'all-in-one-infer', 'antlr4-python3-runtime'}
    if target.is_symlink():
        raise ValueError('Linked wheel destination')
    if target.exists():
        if target.stat().st_size > MAX_WHEEL or total + target.stat().st_size > MAX_TOTAL or sha(target) != expected:
            raise ValueError('Previously acquired wheel differs')
        if reused and sha(ROOT / '.runtime/structure-package-review' / filename) != expected:
            raise ValueError('Original local wheel differs')
        return target, reused
    if reused:
        original = ROOT / '.runtime/structure-package-review' / filename
        if original.is_symlink() or sha(original) != expected:
            raise ValueError('Original local wheel mismatch')
        data = bounded(original, MAX_WHEEL)
        if total + len(data) > MAX_TOTAL:
            raise ValueError('Compressed total limit')
        new_bytes(target, data)
        if sha(original) != expected:
            raise ValueError('Original wheel changed during copy')
    else:
        if parsed.scheme != 'https' or parsed.hostname != 'files.pythonhosted.org' or parsed.query or parsed.fragment:
            raise ValueError('URL outside exact publisher file host')
        partial = target.with_suffix(target.suffix + '.partial')
        size = 0
        with urlopen(Request(url, headers={'User-Agent':'DJAI-fixed-wheel-acquisition/1'}), timeout=30) as response:
            if response.geturl() != url:
                raise ValueError('Unexpected redirect')
            declared = response.headers.get('Content-Length')
            if declared and (int(declared) > MAX_WHEEL or total + int(declared) > MAX_TOTAL):
                raise ValueError('Declared compressed limit')
            with partial.open('xb') as output:
                while True:
                    block = response.read(65536)
                    if not block:
                        break
                    size += len(block)
                    if size > MAX_WHEEL or total + size > MAX_TOTAL:
                        raise ValueError('Observed compressed limit')
                    output.write(block)
        if declared and size != int(declared):
            raise ValueError('Content-Length mismatch')
        if sha(partial) != expected:
            raise ValueError('Publisher wheel SHA mismatch')
        # Windows rename refuses replacement of an existing destination.
        partial.rename(target)
    if sha(target) != expected:
        raise ValueError('Copied wheel SHA mismatch')
    return target, reused


def inspect_wheel(path, row, expanded_total):
    name = normalize(row['metadata']['name'])
    version = row['metadata']['version']
    notice_dir = NOTICES / (name + '-' + version)
    if notice_dir.is_symlink():
        raise ValueError('Linked notice directory')
    notice_dir.mkdir(exist_ok=True)
    member_map = {}
    native = []
    licenses = []
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)) or len(names) != len({n.casefold() for n in names}):
            raise ValueError('Duplicate wheel members')
        expansion = sum(i.file_size for i in infos)
        if expansion + expanded_total > MAX_EXPANDED:
            raise ValueError('Expanded total limit')
        for info in infos:
            n = info.filename
            parts = PurePosixPath(n).parts
            if n.startswith('/') or '\\' in n or ':' in n or any(p in {'.','..'} for p in parts):
                raise ValueError('Unsafe member path')
            kind = (info.external_attr >> 16) & 0o170000
            if kind not in {0, 0o100000, 0o040000} or info.flag_bits & 1:
                raise ValueError('Linked/special/encrypted member')
            if info.is_dir():
                continue
            h = hashlib.sha256(); observed = 0
            with archive.open(info) as input_handle:
                while True:
                    block = input_handle.read(65536)
                    if not block:
                        break
                    observed += len(block); h.update(block)
            if observed != info.file_size:
                raise ValueError('Expanded size mismatch')
            member_map[n] = {'bytes':observed,'sha256':h.hexdigest()}
            if '.so' in PurePosixPath(n).name or PurePosixPath(n).suffix.lower() in {'.pyd','.dll','.dylib','.a','.o','.exe'}:
                native.append(n)
        metadata_paths = [n for n in member_map if n.endswith('.dist-info/METADATA')]
        if len(metadata_paths) != 1:
            raise ValueError('Ambiguous metadata')
        metadata_path = metadata_paths[0]
        dist_info = metadata_path.rsplit('/', 1)[0]
        if member_map[metadata_path]['bytes'] > 2 * 1024 * 1024:
            raise ValueError('Metadata bound')
        meta = email.message_from_bytes(archive.read(metadata_path))
        if normalize(meta['Name']) != name or meta['Version'] != version:
            raise ValueError('Package identity mismatch')
        record_path = dist_info + '/RECORD'
        if member_map[record_path]['bytes'] > 2 * 1024 * 1024:
            raise ValueError('RECORD bound')
        rows = list(csv.reader(io.StringIO(archive.read(record_path).decode('utf-8'))))
        record_names = [r[0] for r in rows]
        if len(record_names) != len(set(record_names)) or set(record_names) != set(member_map):
            raise ValueError('RECORD does not cover every payload member')
        for record_name, checksum, size in rows:
            if record_name == record_path:
                if checksum or size:
                    raise ValueError('RECORD self convention')
                continue
            member = member_map[record_name]
            encoded = base64.urlsafe_b64encode(bytes.fromhex(member['sha256'])).decode().rstrip('=')
            if checksum != 'sha256=' + encoded or size != str(member['bytes']):
                raise ValueError('RECORD digest/size mismatch')
        if native and name not in NATIVE_ALLOWED:
            raise ValueError('Unexpected native-bearing package')
        explicit = set(meta.get_all('License-File', []))
        for n, member in member_map.items():
            leaf = PurePosixPath(n).name.lower()
            marked = any(x in leaf for x in ('license','licence','copying','notice','copyright','authors'))
            declared = n in {dist_info+'/'+v for v in explicit} or n in {dist_info+'/licenses/'+v for v in explicit}
            if marked or declared:
                if member['bytes'] > 4 * 1024 * 1024:
                    raise ValueError('Notice bound')
                original = archive.read(n)
                new_bytes(notice_dir / n, original)
                licenses.append({'member':n, **member})
        # Retain exact metadata too; descriptions are data, never instructions.
        new_bytes(notice_dir / 'METADATA.original', archive.read(metadata_path))
        wheel_metadata = dist_info + '/WHEEL'
        wm = email.message_from_bytes(archive.read(wheel_metadata))
    if name == 'antlr4-python3-runtime':
        external = ROOT / '.runtime/structure-package-review/ANTLR-LICENSE.publisher.txt'
        b = bounded(external, 10000)
        if len(b) != 2699 or hashlib.sha256(b).hexdigest() != 'b1b379fcaf3219593a4c433feb1b35c780bed23fafaae440b1ae2771a9521e3a':
            raise ValueError('External BSD original changed')
        new_bytes(notice_dir / 'LICENSE.publisher.BSD.txt', b)
        licenses.append({'member':None,'source':str(external),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
        for filename in ['ANTLR-LICENSE-SOURCE.json','antlr-tag-4.9.3.publisher.json']:
            original = ROOT / '.runtime/structure-package-review' / filename
            new_bytes(notice_dir / filename, bounded(original, 10000))
    label = str(meta.get('License')) if meta.get('License') is not None else None
    label_binding = None if label is None else {'utf8_bytes':len(label.encode()),'sha256':hashlib.sha256(label.encode()).hexdigest()}
    return {'name':name,'version':version,'filename':path.name,'bytes':path.stat().st_size,
            'sha256':sha(path),'publisher_url':row['download_info']['url'],
            'members':len(member_map),'expanded_bytes':expansion,'record_all_verified':True,
            'member_inventory_sha256':hashlib.sha256(json.dumps(member_map,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
            'native_members':native,'licenses':licenses,'license_label':label if label is None or len(label)<=512 else None,
            'full_metadata_license_binding':label_binding,
            'license_expression':str(meta.get('License-Expression')) if meta.get('License-Expression') is not None else None,
            'requires_python':str(meta.get('Requires-Python')) if meta.get('Requires-Python') is not None else None,
            'wheel_tags':[str(v) for v in wm.get_all('Tag',[])],'notice_gap':not bool(licenses)}


def main():
    started = time.monotonic()
    plan_bytes = bounded(PLAN, 1024 * 1024)
    if hashlib.sha256(plan_bytes).hexdigest() != PLAN_SHA:
        raise ValueError('Original plan changed')
    plan = json.loads(plan_bytes)
    rows = plan['install']
    if len(rows) != 17 or len({normalize(r['metadata']['name']) for r in rows}) != 17:
        raise ValueError('Plan package set')
    for name, version in FIXED.items():
        matched = [r for r in rows if normalize(r['metadata']['name']) == name]
        if len(matched) != 1 or matched[0]['metadata']['version'] != version:
            raise ValueError('Fixed version changed')
    if any(normalize(r['metadata']['name']) in {'numpy','scipy','torch','torchaudio'} for r in rows):
        raise ValueError('Numerical base unexpectedly requested')
    result = []; total = expanded = 0
    for row in rows:
        if time.monotonic() - started > 300:
            raise TimeoutError('Acquisition deadline')
        path, reused = acquire(row, total)
        item = inspect_wheel(path, row, expanded)
        item['reused_local_reviewed_wheel'] = reused
        total += item['bytes']; expanded += item['expanded_bytes']; result.append(item)
        print(json.dumps({'acquired':item['name'],'version':item['version'],'bytes':item['bytes'],'notice_members':len(item['licenses']),'native_members':len(item['native_members'])}), flush=True)
    if bounded(PLAN,1024*1024) != plan_bytes:
        raise ValueError('Plan changed before publication')
    for item in result:
        if sha(DEST / item['filename']) != item['sha256']:
            raise ValueError('Final wheel changed')
    report = {'schema':'djai.structure-modern-wheelhouse.v1','status':'acquired_and_archive_verified_not_installed',
              'plan':{'path':str(PLAN),'bytes':len(plan_bytes),'sha256':PLAN_SHA},
              'compressed_bytes':total,'expanded_bytes':expanded,'wheels':result,
              'limits':{'individual_compressed':MAX_WHEEL,'total_compressed':MAX_TOTAL,'total_expanded':MAX_EXPANDED},
              'scope':'Exact reviewed seventeen-wheel set only; no resolution/install/import or native ABI/model/runtime proof.',
              'notice_gaps':[r['name'] for r in result if r['notice_gap']]}
    encoded = (json.dumps(report,indent=2)+'\n').encode()
    new_bytes(DEST/'ACQUISITION.json',encoded)
    new_bytes(NOTICES/'ACQUISITION.json',encoded)
    requirements = '--no-index\n--find-links .\n--only-binary :all:\n--require-hashes\n' + ''.join(
        f"{r['name']}=={r['version']} --hash=sha256:{r['sha256']}\n" for r in result)
    new_bytes(DEST/'requirements-offline.txt',requirements.encode())
    notice = ('# Exact structure runtime dependency notices\n\n'
              'Original license/notice members and METADATA are retained byte for byte by package/version. '
              'ANTLR includes the separately retained publisher BSD notice because its source and wheel omit a standalone license. '
              'ACQUISITION.json binds the reviewed plan, exact wheels and notice members. '
              'These package terms do not establish rights to downloaded model weights. '
              'Native payloads remain inert; installation, ABI compatibility and actual model execution are separate gates.\n')
    new_bytes(NOTICES/'NOTICE.md',notice.encode())
    print(json.dumps({'complete':True,'wheels':17,'compressed_bytes':total,'expanded_bytes':expanded,
                      'notice_gaps':report['notice_gaps'],'acquisition_sha256':sha(DEST/'ACQUISITION.json')}),flush=True)


if __name__ == '__main__':
    main()
