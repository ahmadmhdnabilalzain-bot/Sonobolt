"""Read-only original-byte inventory; run only by root on the existing cloud host."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import time

ROOT = Path('/workspaces/djai-engine')
BASE = '.runtime/artbeat-timing333-transfer-preparation/'
ADAPTER = {'path': BASE + 'PREFLIGHT-ROWS.json', 'bytes': 58913,
           'sha256': '7b9494ebd3f3dad626b37d76cca022b5302f012f45cb33a1f48133f1d3f79d6d'}
PLAN = {'path': BASE + 'TRANSFER-PLAN.json', 'bytes': 68421,
        'sha256': '5c5113d421773d4911b6aee8b8c396c1072f6f3ee42a979a0329c9a80ab4d314'}
FREEZE = {'path': 'development/artbeat-timing-diagnostic-candidate/implementation/SOURCE-SUCCESSOR-FREEZE.json',
          'bytes': 59920, 'sha256': '06d108f63ebcf1c30b7efb481c87cc7f2149881b78567caffdb55634a4358b1f'}
START = time.monotonic()


def deadline():
    if time.monotonic() - START > 120:
        raise ValueError('Original 120-second metadata inspection allowance expired')


def checked_row(row):
    if not isinstance(row, dict) or set(row) != {'path', 'bytes', 'sha256'}:
        raise ValueError('Unexpected identity-row shape')
    name = row['path']
    if (not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_./-]+', name)
            or PurePosixPath(name).is_absolute()
            or any(part in ('', '.', '..') for part in name.split('/'))):
        raise ValueError('Unsafe relative path')
    if type(row['bytes']) is not int or not 0 <= row['bytes'] <= 16 * 1024 * 1024:
        raise ValueError('Unexpected metadata byte limit')
    if not isinstance(row['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', row['sha256']):
        raise ValueError('Unexpected SHA256')
    return row


def physical(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink,
            st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def parents(path):
    result = []
    for parent in reversed(path.parents):
        st = parent.lstat()
        if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode):
            raise ValueError('Non-original directory ancestry')
        # Directory mtime may legitimately change during unrelated root activity.
        result.append((str(parent), st.st_dev, st.st_ino, st.st_mode))
    return tuple(result)


def observe(row, *, retain=False):
    """Stream fixed metadata, refusing links, aliases and races; never follow a missing path."""
    checked_row(row)
    deadline()
    path = ROOT / row['path']
    try:
        ancestry = parents(path)
        before = path.lstat()
    except FileNotFoundError:
        return {'classification': 'missing', 'expected': row}, None, None
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError('Expected single-link regular file')
    # A changed file cannot cause an unbounded read merely by matching an old path.
    if before.st_size > 16 * 1024 * 1024:
        raise ValueError('Metadata file exceeds fixed 16MiB cap')
    digest = hashlib.sha256()
    chunks = [] if retain else None
    total = 0
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as handle:
        original_fd = physical(os.fstat(handle.fileno()))
        if original_fd != physical(before):
            raise ValueError('Path/FD original identity mismatch')
        while True:
            deadline()
            data = handle.read(1024 * 1024)
            if not data:
                break
            total += len(data)
            if total > 16 * 1024 * 1024:
                raise ValueError('Metadata read exceeds fixed cap')
            digest.update(data)
            if retain:
                chunks.append(data)
        if physical(os.fstat(handle.fileno())) != original_fd:
            raise ValueError('Original FD changed during inspection')
    if physical(path.lstat()) != physical(before) or parents(path) != ancestry:
        raise ValueError('Original path or ancestry changed during inspection')
    actual = {'path': row['path'], 'bytes': total, 'sha256': digest.hexdigest()}
    classification = 'current' if actual == row else 'unexpected'
    return {'classification': classification, 'expected': row, 'actual': actual}, (b''.join(chunks) if retain else None), (physical(before), ancestry)


def main():
    if (len(sys.argv) != 4 or sys.argv[1:3] != ['--inspect', '--script-sha256']
            or not re.fullmatch(r'[0-9a-f]{64}', sys.argv[3]) or Path.cwd() != ROOT
            or Path(__file__).absolute() != ROOT / (BASE + 'inspect_cloud_sources.py')):
        raise ValueError('Require fixed existing cloud root, script path and reviewed --script-sha256')
    retained_inputs = []
    self_row = {'path': BASE + 'inspect_cloud_sources.py',
                'bytes': Path(__file__).lstat().st_size, 'sha256': sys.argv[3]}
    self_observation, _, self_owner = observe(self_row)
    if self_observation['classification'] != 'current':
        raise ValueError('Reviewed inspector source changed before inspection')
    retained_inputs.append((self_row, self_owner))
    inputs = []
    for row in (ADAPTER, PLAN):
        observed, raw, owner = observe(row, retain=True)
        if observed['classification'] != 'current':
            raise ValueError('Pinned inspection metadata is missing or changed: ' + row['path'])
        inputs.append(json.loads(raw))
        retained_inputs.append((row, owner))
    adapter, plan = inputs
    owned = adapter['files']
    external = adapter['external_files']
    if (adapter['expected_row_count'] != 333 or len(owned) != 39 or len(external) != 294
            or adapter['original_source_freeze'] != FREEZE or plan['source_freeze'] != FREEZE
            or plan['external_paths_never_overwrite_different_bytes'] != external):
        raise ValueError('Pinned adapter/plan membership disagreement')
    rows = owned + external
    for row in rows:
        checked_row(row)
    if len({row['path'] for row in rows}) != 333:
        raise ValueError('Duplicate original source path')
    replacements = plan['candidate_replacements_require_prior312_or_current_exact']
    if len(replacements) != 8:
        raise ValueError('Unexpected prior312 replacement scope')
    expected_by_path = {row['path']: row for row in owned}
    prior = {}
    for item in replacements:
        current, old = checked_row(item['current']), checked_row(item['prior312'])
        if current != expected_by_path.get(current['path']) or current['path'] != old['path']:
            raise ValueError('Prior identity not bound to owned current row')
        prior[current['path']] = old
    if len(prior) != 8:
        raise ValueError('Duplicate prior312 identity')
    counts = {scope: dict.fromkeys(('current', 'missing', 'prior312-only', 'unexpected'), 0)
              for scope in ('owned', 'external')}
    findings = []
    for scope, members in (('owned', owned), ('external', external)):
        for row in members:
            try:
                observation, _, _ = observe(row)
                if (observation['classification'] == 'unexpected' and scope == 'owned'
                        and observation['actual'] == prior.get(row['path'])):
                    observation['classification'] = 'prior312-only'
                    observation['allowed_prior312'] = prior[row['path']]
            except (OSError, ValueError) as exc:
                observation = {'classification': 'unexpected', 'expected': row,
                               'error': type(exc).__name__ + ': ' + str(exc)}
            counts[scope][observation['classification']] += 1
            if observation['classification'] != 'current':
                observation['scope'] = scope
                findings.append(observation)
    # The authoritative freeze is separate from the declared 333 member rows.
    try:
        freeze_observation, freeze_raw, _ = observe(FREEZE, retain=True)
        if freeze_observation['classification'] == 'current':
            freeze = json.loads(freeze_raw)
            if freeze['owned'] != owned or freeze['external'] != external:
                raise ValueError('Original333 freeze/adapter row association mismatch')
    except (OSError, ValueError) as exc:
        freeze_observation = {'classification': 'unexpected', 'expected': FREEZE,
                              'error': type(exc).__name__ + ': ' + str(exc)}
    for row, owner in retained_inputs:
        observed, _, final_owner = observe(row)
        if observed['classification'] != 'current' or final_owner != owner:
            raise ValueError('Original inspection metadata changed before publication')
    unexpected = sum(part['unexpected'] for part in counts.values())
    hold = unexpected != 0 or freeze_observation['classification'] == 'unexpected'
    payload = {'schema': 'timing333-read-only-cloud-source-classification-v1',
               'counts': counts, 'checked_members': 333, 'noncurrent_rows': findings,
               'source_freeze': freeze_observation, 'hold': hold,
               'all333_and_primary_freeze_current': not hold and len(findings) == 0
                   and freeze_observation['classification'] == 'current',
               'scope': 'One read-only bounded byte/physical observation; not a numerical or final admission gate.',
               'elapsed_seconds': time.monotonic() - START,
               'inspector_reference': self_row, 'adapter_reference': ADAPTER, 'plan_reference': PLAN}
    print(json.dumps(payload, sort_keys=True, allow_nan=False))
    return 1 if hold else 0


if __name__ == '__main__':
    raise SystemExit(main())
