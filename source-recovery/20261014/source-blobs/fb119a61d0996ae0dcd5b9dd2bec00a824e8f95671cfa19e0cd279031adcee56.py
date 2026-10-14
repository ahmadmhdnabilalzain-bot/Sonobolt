"""Root-invoked, one-use metadata intake; preparation does not execute this file."""
import hashlib
import io
import json
import os
import stat
import subprocess
import threading
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / '.runtime/ci-96c1e07-review/selected-37937753591-attempt1'
PREFIX = 'repos/ahmadmhdnabilalzain-bot/djai-engine/'
RUN_ID = 37937753591
ATTEMPT = 1
HEAD_SHA = '96c1e07c34925614801fabf9b7c168e2de0d67b8'
MAX_ARCHIVE = 64 * 1024**2
MAX_LEAF = 16 * 1024**2
MAX_TOTAL = 256 * 1024**2
JOBS = {
    'base-verification-ubuntu-24.04': 'Base software (ubuntu-24.04)',
    'base-verification-windows-2022': 'Base software (windows-2022)',
    'repair-candidate-verification': 'Repair candidates (manual)',
    'connected-candidate-verification': 'Connected transport and timing candidates (manual)',
    'cpu-torch-verification': 'CPU PyTorch software (manual)',
    **{'adjacent-set-' + scope: 'Adjacent set (' + scope + ')' for scope in
       ('library_sixteen', 'library_twenty', 'process_six', 'process_twenty')},
}
EXCLUDED = {'Development container smoke check (manual)', 'Unfinished staged software (manual)'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stamp(path):
    s = path.lstat()
    require(not path.is_symlink() and not getattr(s, 'st_file_attributes', 0) & 0x400,
            'Linked or reparse intake path')
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def parent_chain(path):
    rows = []
    for p in (path, *path.parents):
        s = stamp(p)
        require(stat.S_ISDIR(s[2]), 'Intake parent is not a directory')
        rows.append((p, s[:3]))
        if p == ROOT:
            return rows
    raise ValueError('Intake outside repository')


def check_parents(rows):
    for path, expected in rows:
        require(stamp(path)[:3] == expected, 'Original intake parent replaced')


def get(path, limit=4 * 1024**2):
    """Capture gh output with fixed memory limits; never include credentials in errors."""
    p = subprocess.Popen(['gh', 'api', PREFIX + path], cwd=ROOT,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    captured = [bytearray(), bytearray()]
    errors = []

    def read(stream, index, maximum):
        try:
            while chunk := stream.read(65536):
                if len(captured[index]) + len(chunk) > maximum:
                    errors.append('API output exceeded fixed bound')
                    p.kill()
                    return
                captured[index].extend(chunk)
        except Exception:
            errors.append('API capture failed')
            p.kill()
        finally:
            stream.close()

    threads = [threading.Thread(target=read, args=(p.stdout, 0, limit)),
               threading.Thread(target=read, args=(p.stderr, 1, 65536))]
    for t in threads:
        t.start()
    try:
        code = p.wait(timeout=60)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
        errors.append('API request timed out')
        code = -1
    finally:
        for t in threads:
            t.join()
    require(not errors and code == 0, 'GitHub metadata request failed or exceeded bound')
    return bytes(captured[0])


def encoded(value):
    return (json.dumps(value, indent=2, allow_nan=False) + '\n').encode()


def save(path, body, ledger, directory_owners):
    check_parents(directory_owners)
    parents = parent_chain(path.parent)
    with path.open('xb') as f:
        owner = os.fstat(f.fileno())
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    original = stamp(path)
    require(original[:3] == (owner.st_dev, owner.st_ino, owner.st_mode)
            and original[3] == 1 and stat.S_ISREG(original[2]), 'Published leaf identity changed')
    require(path.read_bytes() == body and stamp(path) == original, 'Published metadata readback failed')
    row = {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
           'sha256': hashlib.sha256(body).hexdigest()}
    ledger.append((path, body, original, parents))
    return row


def prove(ledger, directory_owners):
    check_parents(directory_owners)
    for path, body, original, parents in ledger:
        check_parents(parents)
        require(stamp(path) == original and path.read_bytes() == body
                and stamp(path) == original, 'Original retained metadata changed')


def validate_run(run):
    require(run['id'] == RUN_ID and run['head_sha'] == HEAD_SHA
            and run['run_attempt'] == ATTEMPT and run['event'] == 'workflow_dispatch'
            and run['path'] == '.github/workflows/verify.yml'
            and run['status'] == 'completed' and run['conclusion'] == 'success',
            'Selected run is not exact completed successful manual attempt')


def validate_jobs(value):
    rows = value['jobs']
    require(value['total_count'] == len(rows) == 11 and len({j['id'] for j in rows}) == 11,
            'Unexpected or paginated job scope')
    require({j['name'] for j in rows} == set(JOBS.values()) | EXCLUDED,
            'Unexpected selected or excluded jobs')
    for j in rows:
        require(j['run_id'] == RUN_ID and j['run_attempt'] == ATTEMPT
                and j['head_sha'] == HEAD_SHA and j['status'] == 'completed', 'Job association differs')
        require(j['conclusion'] == ('skipped' if j['name'] in EXCLUDED else 'success'),
                'Required job did not actually succeed or excluded scope executed')
    return rows


def main():
    source = Path(__file__).resolve()
    source_body, source_stamp = source.read_bytes(), stamp(source)
    runraw = get(f'actions/runs/{RUN_ID}')
    run = json.loads(runraw)
    validate_run(run)
    jobs_path = f'actions/runs/{RUN_ID}/attempts/{ATTEMPT}/jobs?per_page=100'
    jobsraw = get(jobs_path)
    jobsvalue = json.loads(jobsraw)
    jobs = validate_jobs(jobsvalue)
    artifacts_path = f'actions/runs/{RUN_ID}/artifacts?per_page=100'
    artraw = get(artifacts_path)
    artifactsvalue = json.loads(artraw)
    artifacts = artifactsvalue['artifacts']
    require(artifactsvalue['total_count'] == len(artifacts) == 9
            and {a['name'] for a in artifacts} == set(JOBS)
            and len({a['id'] for a in artifacts}) == 9, 'Exact nine artifacts absent, duplicated or paginated')
    # Reserve only after API success; existing intake can never be replayed or overwritten.
    DEST.parent.mkdir(exist_ok=True)
    original_parent = parent_chain(DEST.parent)
    DEST.mkdir(exist_ok=False)
    directories = parent_chain(DEST)
    check_parents(original_parent)
    for name in ('archives', 'extracted'):
        (DEST / name).mkdir(exist_ok=False)
        directories.extend(parent_chain(DEST / name))
    ledger = []
    save(DEST / 'run.json', runraw, ledger, directories)
    save(DEST / 'jobs.json', jobsraw, ledger, directories)
    save(DEST / 'artifacts.json', artraw, ledger, directories)
    reports, expanded_total, archive_total = [], 0, 0
    for name, label in JOBS.items():
        a = next(a for a in artifacts if a['name'] == name)
        require(not a['expired'] and a['workflow_run']['id'] == RUN_ID
                and a['workflow_run']['head_sha'] == HEAD_SHA
                and 0 < a['size_in_bytes'] <= MAX_ARCHIVE, 'Artifact association/size differs')
        raw = get(f"actions/artifacts/{a['id']}/zip", MAX_ARCHIVE)
        archive_total += len(raw)
        require(archive_total <= MAX_TOTAL, 'Aggregate ZIP bound exceeded')
        archive = save(DEST / 'archives' / (name + '.zip'), raw, ledger, directories)
        require(a['digest'] == 'sha256:' + archive['sha256'], 'Original GitHub archive digest differs')
        folder = DEST / 'extracted' / name
        folder.mkdir(exist_ok=False)
        directories.extend(parent_chain(folder))
        leaves = []
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries = z.infolist()
            require(len(entries) <= 4096 and len({i.filename.casefold() for i in entries}) == len(entries),
                    'Duplicate/case-colliding ZIP member or entry bound')
            require(sum(i.file_size for i in entries) <= MAX_ARCHIVE, 'Expanded archive bound exceeded')
            for item in entries:
                s = PurePosixPath(item.filename)
                require(item.filename and not s.is_absolute() and s.parts
                        and '..' not in s.parts and '\\' not in item.filename and ':' not in item.filename
                        and '\x00' not in item.filename
                        and item.filename.rstrip('/') == s.as_posix(), 'Unsafe/noncanonical ZIP path')
                mode = item.external_attr >> 16
                require(not stat.S_ISLNK(mode) and stat.S_IFMT(mode) in (0, stat.S_IFREG, stat.S_IFDIR)
                        and not item.flag_bits & 1, 'Linked/special/encrypted ZIP member')
                if item.is_dir():
                    continue
                require(0 <= item.file_size <= MAX_LEAF
                        and s.suffix in ('.json', '.xml', '.txt', '.log', '.py', '.md', '.yml', '.yaml'),
                        'Nonmetadata ZIP member or leaf bound')
                expanded_total += item.file_size
                require(expanded_total <= MAX_TOTAL, 'Aggregate expanded bound exceeded')
                p = folder.joinpath(*s.parts)
                for parent in reversed(p.parent.relative_to(folder).parents):
                    if parent != Path('.'):
                        (folder / parent).mkdir(exist_ok=True)
                p.parent.mkdir(parents=True, exist_ok=True)
                directories.extend(parent_chain(p.parent))
                with z.open(item) as stream:
                    body = stream.read(MAX_LEAF + 1)
                    require(len(body) == item.file_size and not stream.read(1), 'ZIP body length differs')
                leaves.append(save(p, body, ledger, directories))
        artifact_post = get(f"actions/artifacts/{a['id']}")
        require(json.loads(artifact_post) == a, 'Artifact API changed during intake')
        post_reference = save(DEST / 'archives' / (name + '-api-post.json'), artifact_post, ledger, directories)
        job = next(j for j in jobs if j['name'] == label)
        reports.append({'artifact_id': a['id'], 'name': name, 'archive': archive,
                        'leaves': leaves, 'job_id': job['id'], 'artifact_api_post': post_reference})
    for label, api_path, expected in (('run', f'actions/runs/{RUN_ID}', run),
                                       ('jobs', jobs_path, jobsvalue),
                                       ('artifacts', artifacts_path, artifactsvalue)):
        post_raw = get(api_path)
        require(json.loads(post_raw) == expected, label + ' API changed during intake')
        save(DEST / (label + '-post.json'), post_raw, ledger, directories)
    prove(ledger, directories)
    require(source.read_bytes() == source_body and stamp(source) == source_stamp, 'Collector source changed')
    report = {'status': 'nine_original_metadata_artifacts_intaken_independent_review_pending',
              'head_sha': HEAD_SHA, 'run_id': RUN_ID, 'run_attempt': ATTEMPT,
              'reports': reports, 'source': {'path': source.relative_to(ROOT).as_posix(),
              'bytes': len(source_body), 'sha256': hashlib.sha256(source_body).hexdigest()},
              'api_job_conclusions': 'nine_success_two_explicit_exclusions_skipped',
              'archive_bytes': archive_total, 'expanded_metadata_bytes': expanded_total,
              'independent_review': 'pending', 'verified_integration': False, 'merge_clearance': False}
    save(DEST / 'INTAKE.json', encoded(report), ledger, directories)
    prove(ledger, directories)
    require(source.read_bytes() == source_body and stamp(source) == source_stamp, 'Collector final source changed')
    print(json.dumps({'original_artifact_archives': 9, 'expanded_metadata_leaves': sum(len(r['leaves']) for r in reports),
                      'independent_review': 'pending', 'verified_integration': False, 'merge_clearance': False}))


if __name__ == '__main__':
    main()
