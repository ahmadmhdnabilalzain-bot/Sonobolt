"""Fixed Linux metadata inspection; no project/package imports or media reads.

This produces an admission proposal, never activates PROTOCOL.json. It hashes
only six declared replay distributions, current source, and three native tools.
It does not certify the operating system or dynamic loader's entire closure.
"""
import csv
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import shutil
import stat
import sys

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT/'development/retained-word-decision-comparison'
SITE = ROOT/'.venv/lib/python3.11/site-packages'
GRANT = ROOT/'.runtime/verification/guarded-aa51f13390a24103a5aa3775ca137948/launcher-grant.json'
GRANT_PIN = (147196, '4525258b5b0c1f31608a44e3df1845078572b0341fd630306968376f59e652c4')
PACKAGES = ('numpy', 'scipy', 'soundfile', 'cffi', 'pycparser', 'psutil')
FINGERPRINT_PACKAGES = ('numpy','scipy','librosa','soundfile','torch','torchaudio',
    'beat-this','openai-whisper','tiktoken','faster-whisper','ctranslate2','tokenizers',
    'all-in-one-infer','madmom-infer','demucs-infer','omegaconf','onnxruntime','soxr')
FAMILY = ROOT/'development/observed-word-unknown-coverage-candidate'
MAX_FILE = 128*1024**2
MAX_TOTAL = 512*1024**2
MAX_ROWS = 10000


def physical(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Physical absolute origin required: '+str(path))
    ancestors = []
    for part in reversed(path.parents):
        value = part.lstat()
        if not stat.S_ISDIR(value.st_mode) or stat.S_ISLNK(value.st_mode):
            raise ValueError('Aliased ancestor: '+str(part))
        ancestors.append((str(part), value.st_dev, value.st_ino))
    value = path.lstat()
    if not stat.S_ISREG(value.st_mode) or value.st_nlink != 1 or value.st_size > MAX_FILE:
        raise ValueError('Bounded single-link regular origin required: '+str(path))
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns), ancestors


def file_row(path, *, buffer=False):
    before, ancestors = physical(path)
    sha = hashlib.sha256(); size = 0; chunks = []
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != before:
            raise ValueError('Opened authority differs.')
        while True:
            block = stream.read(min(1024**2, before[2]-size+1))
            if not block: break
            size += len(block)
            if size > before[2]: raise ValueError('Origin grew during read.')
            sha.update(block)
            if buffer: chunks.append(block)
        closed = os.fstat(stream.fileno())
        if (closed.st_dev, closed.st_ino, closed.st_size, closed.st_mtime_ns, closed.st_ctime_ns) != before:
            raise ValueError('Descriptor authority changed.')
    if size != before[2] or physical(path) != (before, ancestors):
        raise ValueError('Origin changed during full hash.')
    return {'path':str(path), 'bytes':size, 'sha256':sha.hexdigest()}, before, b''.join(chunks)


def main():
    if sys.platform != 'linux' or not sys.dont_write_bytecode or len(sys.argv) != 1:
        raise ValueError('Fixed Linux -B metadata command only.')
    own, own_stamp, _ = file_row(HERE/'inspect_runtime_metadata.py')
    grant_row, grant_stamp, raw = file_row(GRANT, buffer=True)
    if (grant_row['bytes'], grant_row['sha256']) != GRANT_PIN:
        raise ValueError('Original qualified grant pin differs.')
    grant = json.loads(raw)
    implementation = grant['execution']['implementation']
    roles = {}; historical = {}; files = {}; stamps = {}; total = 0

    def retain(path):
        nonlocal total
        row, stamp, _ = file_row(path)
        if str(path) in files:
            if files[str(path)] != row or stamps[str(path)] != stamp:
                raise ValueError('Attempted origin rebaseline.')
            return row
        total += row['bytes']
        if total > MAX_TOTAL or len(files) >= MAX_ROWS:
            raise ValueError('Selected metadata inventory exceeds declared bounds.')
        files[str(path)] = row; stamps[str(path)] = stamp
        return row

    for role in ('python', 'ffmpeg', 'ffprobe'):
        original = Path(implementation[role+'_path'])
        historical[role] = retain(original)
        if historical[role]['sha256'] != implementation[role+'_sha256']:
            raise ValueError('Original native runtime changed: '+role)
        if role == 'python':
            actual = Path(sys.executable).resolve()
        else:
            local = ROOT/'.runtime/ffmpeg'/role
            spelling = str(local) if local.exists() else shutil.which(role)
            if not spelling: raise ValueError('Current native locator is missing: '+role)
            actual = Path(spelling).resolve()
        roles[role] = retain(actual)
        if roles[role] != historical[role]:
            raise ValueError('Current locator differs from original qualified native origin: '+role)
    metadata = {}; selected_members = {}
    distributions = {}
    # stdlib metadata parses installed records without importing their packages.
    for distribution in importlib.metadata.distributions(path=[str(SITE)]):
        name = distribution.metadata['Name'].lower().replace('_','-')
        if name in PACKAGES:
            if name in distributions: raise ValueError('Duplicate selected distribution.')
            distributions[name] = distribution
    if set(distributions) != set(PACKAGES):
        raise ValueError('Selected replay dependency is missing.')
    for name in PACKAGES:
        distribution = distributions[name]
        members = list(distribution.files or ())
        records = [member for member in members if str(member).endswith('.dist-info/RECORD')]
        if len(records) != 1 or len(members) > MAX_ROWS:
            raise ValueError('Selected distribution lacks one bounded RECORD.')
        record = Path(distribution.locate_file(records[0])).absolute()
        if record.resolve() != record or not record.is_relative_to(SITE):
            raise ValueError('Selected RECORD escaped physical primary site-packages.')
        record_row, _, raw = file_row(record, buffer=True)
        retain(record)
        rows = list(csv.reader(io.StringIO(raw.decode('utf-8'))))
        if len(rows) > MAX_ROWS or any(len(row) != 3 for row in rows):
            raise ValueError('Malformed/broad selected RECORD.')
        paths = []
        for relative, encoded, declared_size in rows:
            if relative.endswith('.pyc') or '__pycache__' in Path(relative).parts:
                continue
            candidate = Path(distribution.locate_file(relative)).absolute()
            # RECORD can declare venv/bin scripts through ../; capture the
            # normalized physical path, but never accept an external file.
            candidate = Path(os.path.normpath(candidate))
            if not candidate.is_relative_to(ROOT/'.venv'):
                raise ValueError('Selected distribution record escaped the primary prefix.')
            row = retain(candidate)
            if declared_size and (not declared_size.isdecimal() or int(declared_size) != row['bytes']):
                raise ValueError('Selected RECORD size differs.')
            if encoded:
                import base64
                algorithm, digest = encoded.split('=',1)
                expected = base64.urlsafe_b64encode(bytes.fromhex(row['sha256'])).rstrip(b'=').decode('ascii')
                if algorithm != 'sha256' or digest != expected:
                    raise ValueError('Selected installed bytes differ from wheel RECORD.')
            paths.append(str(candidate))
        metadata[name] = {'version':distribution.version, 'record':record_row,
                          'declared_non_bytecode_files':len(paths)}
        selected_members[name] = sorted(paths)
    fingerprint_metadata = {}
    for name in FINGERPRINT_PACKAGES:
        try:
            distribution = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            fingerprint_metadata[name] = {'status':'missing','version':None,'metadata':None}
            continue
        members = [member for member in (distribution.files or ())
                   if str(member).endswith('.dist-info/METADATA')]
        if len(members) != 1:
            raise ValueError('Fingerprint package lacks one declared METADATA.')
        path = Path(os.path.normpath(distribution.locate_file(members[0])))
        # Bind only the small metadata read by genuine cache.fingerprint.
        # Never import or inventory those additional model distributions.
        if physical(path)[0][2] > 1024**2:
            raise ValueError('Fingerprint metadata exceeds the small declared bound.')
        row = retain(path)
        fingerprint_metadata[name] = {'status':'present','version':distribution.version,'metadata':row}
    source_paths = tuple(sorted((ROOT/'src/djai').glob('*.py')))
    for path in source_paths: retain(path)
    for path in (HERE/'driver_candidate.py', HERE/'entry_candidate.py', HERE/'inspect_runtime_metadata.py',
                 ROOT/'scripts/run_guarded_check.py',
                 ROOT/'development/observed-word-planner-candidate/originals/set_planner.py',
                 FAMILY/'set_planner.py', FAMILY/'mix_job.py', FAMILY/'word_execution.py', FAMILY/'cut_boundaries.py'):
        retain(path)
    # Full selected bytes are rechecked after collection; no timestamp-only
    # proof and no project callbacks or numeric work occur between these reads.
    for path, original in files.items():
        row, stamp, _ = file_row(Path(path))
        if row != original or stamp != stamps[path]: raise ValueError('Selected authority changed after collection.')
    if (tuple(sorted((ROOT/'src/djai').glob('*.py'))) != source_paths
            or file_row(GRANT)[:2] != (grant_row, grant_stamp)
            or file_row(HERE/'inspect_runtime_metadata.py')[:2] != (own, own_stamp)):
        raise ValueError('Original metadata/source membership changed.')
    for name, expected in fingerprint_metadata.items():
        try:
            distribution = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            if expected['status'] != 'missing': raise ValueError('Original fingerprint package disappeared.')
            continue
        if expected['status'] != 'present' or distribution.version != expected['version']:
            raise ValueError('Original fingerprint version/missing state changed.')
        members = [member for member in (distribution.files or ())
                   if str(member).endswith('.dist-info/METADATA')]
        if (len(members) != 1 or str(Path(os.path.normpath(distribution.locate_file(members[0]))))
                != expected['metadata']['path']):
            raise ValueError('Original fingerprint metadata origin changed.')
    result = {'schema':'retained-word-runtime-observation-v1', 'status':'metadata_collected_not_admitted',
              'original_grant':grant_row, 'runtime_roles':roles, 'packages':metadata,
              'selected_distribution_members':selected_members,
              'fingerprint_metadata':fingerprint_metadata,
              'code_and_runtime_files':[files[path] for path in sorted(files)],
              'physical':{path:list(stamps[path]) for path in sorted(stamps)},
              'logical_bytes':total,
              'scope':'Six declared replay distributions excluding bytecode; only small METADATA/missing states for the18 cache fingerprint package lookups; current src/djai, reviewed replay sources and original native origins. No project/package execution, media/model/gold reads, inference or rendering.',
              'limitations':['No exhaustive OS/stdlib/dynamic-loader closure.', 'Package versions/origins are current observations, not historical package qualification.', 'Protocol remains inactive until root reviews and pins this exact receipt.']}
    print(json.dumps(result, sort_keys=True, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
