"""Inactive one-use metadata proposal generator; root alone invokes after review.

Reads stdlib metadata and bytes only. Writes a fresh ignored proposal tree; never
installs canonical sources, runs target code, changes Git, or dispatches CI.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

MAX = 16 * 1024 * 1024
CI = 'development/pyin-production-ci-candidate/'
PRIVATE = 'development/pyin-production-integration-candidate/'
OLD = 'development/adjacent-set-ci-admission-candidate/PUBLICATION-MANIFEST.json'
OLD_SHA = '204175ba381ddcb8799fc83f76765823d84d9e038dcb0e6ffaf759e14490c907'
PROPOSAL = 'development/pyin-current-adjacent-metadata-proposal/'
ORIGIN = PRIVATE + 'SOURCE-ORIGIN.json'
CONTROLS = [PRIVATE + 'tests/' + name for name in
            ('conftest.py', 'test_exact_viterbi.py', 'test_pitch_connection.py',
             'test_pyin_implementation_closure.py')]
SIX = ['automatic_analysis.py', 'mix_controller.py', 'pitch_tracking.py',
       'pitch_worker.py', 'pyin_exact.py', 'pyin_frontend.py']


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False,
                       allow_nan=False) + '\n').encode('utf-8')


def triple(path, raw):
    return {'path': path, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parent_chain(path):
    parents = []
    for parent in path.parents:
        s = parent.lstat()
        require(parent.resolve() == parent and not parent.is_symlink()
                and stat.S_ISDIR(s.st_mode)
                and not getattr(s, 'st_file_attributes', 0) & 0x400,
                'Indirect metadata ancestor.')
        parents.append((str(parent), s.st_dev, s.st_ino, s.st_mode))
    return tuple(parents)


def direct(path):
    item = path.lstat()
    require(path.is_absolute() and path.resolve() == path and not path.is_symlink()
            and stat.S_ISREG(item.st_mode) and item.st_nlink == 1
            and not getattr(item, 'st_file_attributes', 0) & 0x400,
            'Original metadata is not a direct single-link regular leaf: ' + str(path))
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink, item.st_size,
            item.st_mtime_ns, item.st_ctime_ns, parent_chain(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True)
    parser.add_argument('--output', required=True,
                        help='Fresh repository-relative .runtime proposal directory.')
    args = parser.parse_args()
    root = Path(args.root).resolve()
    held = {}

    def path(spelling):
        rel = PurePosixPath(spelling)
        require(type(spelling) is str and rel.as_posix() == spelling
                and not rel.is_absolute() and rel.parts and '..' not in rel.parts
                and '\\' not in spelling and ':' not in spelling,
                'Unsafe metadata path.')
        return root.joinpath(*rel.parts)

    def read(spelling, expected=None):
        p = path(spelling); before = direct(p)
        require(before[4] <= MAX, 'Metadata exceeds16MiB.')
        with p.open('rb') as stream:
            first = os.fstat(stream.fileno())
            fd = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                            s.st_size, s.st_mtime_ns)
            require(fd(first) == before[:6], 'Original metadata FD differs.')
            raw = stream.read(MAX + 1)
            require(fd(os.fstat(stream.fileno())) == before[:6], 'Metadata FD changed.')
        require(direct(p) == before and len(raw) == before[4], 'Metadata changed while reading.')
        row = triple(spelling, raw)
        if expected is not None:
            require(row == {k: expected[k] for k in ('path', 'bytes', 'sha256')},
                    'Declared original metadata bytes differ: ' + spelling)
        if spelling in held:
            require(held[spelling] == (before, raw), 'Original metadata epoch changed.')
        held[spelling] = before, raw
        return raw, row

    def json_read(spelling, expected=None):
        raw, row = read(spelling, expected)
        return json.loads(raw, parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s))), row

    old, old_ref = json_read(OLD, {'path': OLD, 'bytes': 199999, 'sha256': OLD_SHA})
    require(old['original_closure_count'] == len(old['original_closure']) == 341
            and len(old['code_files']) == 319 and len(old['packet_files']) == 12
            and len(old['literal_metadata']) == 22, 'Original fixed membership differs.')
    proposal, proposal_ref = json_read(PROPOSAL + 'PROPOSAL.json', {
        'path': PROPOSAL + 'PROPOSAL.json', 'bytes': 3248,
        'sha256': '69bab4b30a279b3004dbac00395132d443dd6e4ee9301fb9c8103159874f323a'})
    require(len(proposal['overlays']) == len(proposal['files']) == 5,
            'Five active overlays and metadata leaves required.')
    origin, origin_ref = json_read(ORIGIN, {'path': ORIGIN, 'bytes': 131343,
        'sha256': '4b0d3fd31a42b7cc34d2057ed4599d3af2bfeab86ea0fcdb6e480c2879e596a5'})
    source_names = sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').glob('*.py'))
    test_names = sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'))
    require(source_names == origin['production_epochs']['integrated']['members']
            and len(source_names) == 116 and len(test_names) == 125
            and test_names == origin['permanent_test_epochs']['integrated']['members'],
            'Root must first install exact reviewed116/125 epoch.')
    sources = [read(p, origin['production_epochs']['integrated']['files'][p])[1] for p in source_names]
    tests = [read(p, origin['permanent_test_epochs']['integrated']['files'][p])[1] for p in test_names]
    replacements = {r['path']: r for r in sources if Path(r['path']).name in SIX}
    for row in proposal['overlays']:
        expected = {k: row[k] for k in ('path', 'bytes', 'sha256')}
        read(row['proposal_path'], {**expected, 'path': row['proposal_path']})
        replacements[row['path']] = read(row['path'], expected)[1]
    pyproject = 'pyproject.toml'
    project_raw, _ = read(PRIVATE + pyproject, origin['files'][PRIVATE + pyproject])
    replacements[pyproject] = read(pyproject, triple(pyproject, project_raw))[1]
    current_meta = []
    for row in proposal['files']:
        read(PROPOSAL + row['path'], {**row, 'path': PROPOSAL + row['path']})
        current_meta.append(read(row['path'], row)[1])
    control_rows = [read(p, origin['files'][p])[1] for p in CONTROLS]

    def rows(items):
        result = {}
        for row in items:
            require(set(row) == {'path', 'bytes', 'sha256'}, 'Nonminimal authority row.')
            require(row['path'] not in result or result[row['path']] == row,
                    'Contradictory authority rows: ' + row['path'])
            result[row['path']] = row
        return [result[p] for p in sorted(result)]

    def update(items):
        return [replacements[row['path']] if row['path'] in replacements else read(row['path'], row)[1]
                for row in items]

    code = rows(update(old['code_files']) + [r for r in sources if r['path'] not in old['production_members']]
                + control_rows)
    published = rows(update(old['published_metadata']) + current_meta)
    packet = rows(update(old['packet_files']) + [origin_ref])
    association_path = CI + 'CURRENT-SOURCE-ASSOCIATION.json'
    control_origin_path = CI + 'CONTROL-SOURCE-ORIGIN.json'
    helper_path = CI + 'prepare_current_ci.py'
    # Counts depend on path membership only, before any helper or metadata hash.
    paths = {r['path'] for r in old['original_closure'] + code + tests + published + packet}
    paths.update((association_path, control_origin_path, helper_path))
    closure_count = len(paths); code_count = len(code)
    helper_raw, helper_before_ref = read(helper_path, {
        'path': helper_path, 'bytes': 27529,
        'sha256': '70f5cf85d335ba19e3f484cd6a39824e447a2e8ca5f231c4964af5efd5377aa2'})
    before1 = b'CURRENT_CLOSURE_COUNT = None'
    before2 = b'CURRENT_CODE_FILES_COUNT = None'
    require(helper_raw.count(before1) == helper_raw.count(before2) == 1,
            'Helper must be exact still-pending reviewed draft.')
    resolved_helper = helper_raw.replace(before1, ('CURRENT_CLOSURE_COUNT = ' + str(closure_count)).encode())
    resolved_helper = resolved_helper.replace(before2, ('CURRENT_CODE_FILES_COUNT = ' + str(code_count)).encode())
    compile(ast.parse(resolved_helper), helper_path, 'exec')
    helper_ref = triple(helper_path, resolved_helper)
    qualifier_ref = read(CI + 'qualify.py', {
        'path': CI + 'qualify.py', 'bytes': 54368,
        'sha256': '08da184b7182cd690fb3bc1208e6d74b295edfc8c1348bc5dc500310bdc68e10'})[1]
    gate_test_ref = read(CI + 'test_current_gate_controls.py', {
        'path': CI + 'test_current_gate_controls.py', 'bytes': 12726,
        'sha256': '2a852c1768202e1690e4af53fa242eec1e3b373331b6fdc790461defaffb90a8'})[1]
    control_origin = {'schema': 'pyin-production-ci-control-source-origin-v1',
        'production_source_members': source_names, 'permanent_test_members': test_names,
        'files': rows(sources + tests + [qualifier_ref, helper_ref, gate_test_ref]),
        'scope': 'Fresh current byte admission; no old-host physical continuity or result inheritance.'}
    control_origin_raw = encoded(control_origin)
    association = {'schema': 'pyin-production-current-source-association-v1',
        'status': 'reviewed_current_source_only', 'production_files': sources,
        'permanent_test_files': tests, 'pyin_control_files': control_rows,
        'source_origin_reference': origin_ref, 'historical_adjacent_manifest_reference': old_ref,
        'scope': 'Current byte admission only; private28 history is not new GitHub/canonical acceptance.'}
    association_raw = encoded(association)
    packet = rows(packet + [helper_ref, triple(control_origin_path, control_origin_raw),
                            triple(association_path, association_raw)])
    original_current = update(old['original_closure'])
    closure = rows(original_current + code + tests + published + packet)
    require(len(closure) == closure_count, 'Membership-first closure count differs.')
    manifest = {key: value for key, value in old.items() if key not in
        ('original_closure', 'original_closure_count', 'code_files', 'test_files',
         'published_metadata', 'packet_files', 'schema', 'status', 'production_members',
         'permanent_test_members')}
    manifest.update(schema='pyin-current-source-adjacent-ci-publication-v1',
        status='reviewed_current_source_only_not_executed', current_closure=closure,
        current_closure_count=closure_count, code_files=code, test_files=tests,
        published_metadata=published, packet_files=packet, production_members=source_names,
        permanent_test_members=test_names, historical_manifest_reference=old_ref,
        historical_original_closure=old['original_closure'], historical_original_closure_count=341)
    outputs = {helper_path: resolved_helper, control_origin_path: control_origin_raw,
               association_path: association_raw, CI + 'PUBLICATION-MANIFEST.json': encoded(manifest)}
    plan = {'schema': 'pyin-current-ci-generation-outline-v1', 'status': 'proposal_only_not_installed',
        'counts': {'current_closure': closure_count, 'code_files': code_count,
                   'production': 116, 'permanent_tests': 125, 'pyin_control_files': 4},
        'historical_manifest_reference': old_ref, 'current_metadata_proposal_reference': proposal_ref,
        'original_helper_reference': helper_before_ref,
        'proposed_files': [triple(p, raw) for p, raw in sorted(outputs.items())],
        'explicit_current_replacements': sorted(replacements),
        'unchanged_historical_fields': ['historical_original_closure341', 'literal_metadata22',
                                       'replay_targets', 'native_backend', 'four_scopes'],
        'excluded_reciprocal_files': ['POLICY.json', 'discover_and_qualify.py', 'verify.yml',
                                    'qualify-integration.yml'],
        'next': 'Root inspects proposal, installs exact allowlist, then final policy/bootstrap/workflow pins are populated and independently reviewed. All four adjacent scopes and canonical28 remain fresh-execution requirements.',
        'tests_executed': False, 'activation': False, 'merge_clearance': False}
    outputs['GENERATION-PLAN.json'] = encoded(plan)
    def membership():
        require(sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').glob('*.py')) == source_names
                and sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py')) == test_names,
                'Whole source/test membership changed during generation.')
    out = path(args.output)
    require(args.output.startswith('.runtime/') and len(PurePosixPath(args.output).parts) == 2,
            'Output must be one fresh direct .runtime child.')
    require(not out.exists(), 'One-use proposal directory already exists.')
    # Finish all callback-capable work and verify held inputs before publication.
    for spelling, (before, raw) in held.items():
        require(direct(path(spelling)) == before and path(spelling).read_bytes() == raw
                and direct(path(spelling)) == before, 'Original input changed before proposal publication.')
    membership()
    parent = out.parent; require(parent.resolve() == parent and not parent.is_symlink(), 'Indirect proposal parent.')
    parent_owner = (parent.lstat().st_dev, parent.lstat().st_ino, parent.lstat().st_mode)
    out.mkdir(); directory_owner = (out.lstat().st_dev, out.lstat().st_ino, out.lstat().st_mode)
    owned = []
    try:
        for spelling, raw in sorted(outputs.items()):
            destination = out / spelling
            destination.parent.mkdir(parents=True, exist_ok=True)
            require((parent.lstat().st_dev, parent.lstat().st_ino, parent.lstat().st_mode) == parent_owner
                    and (out.lstat().st_dev, out.lstat().st_ino, out.lstat().st_mode) == directory_owner,
                    'Original proposal directory changed before publication.')
            original_parents = parent_chain(destination)
            with destination.open('xb') as stream:
                s = os.fstat(stream.fileno()); owner = (s.st_dev, s.st_ino, s.st_mode, s.st_nlink)
                owned.append((destination, owner, original_parents)); stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            measured = direct(destination)
            require(measured[:4] == owner and measured[-1] == original_parents
                    and destination.read_bytes() == raw and direct(destination) == measured,
                    'Original owned proposal changed.')
        for spelling, (before, raw) in held.items():
            require(direct(path(spelling)) == before and path(spelling).read_bytes() == raw
                    and direct(path(spelling)) == before, 'Original input changed after publication.')
        membership()
        require((parent.lstat().st_dev, parent.lstat().st_ino, parent.lstat().st_mode) == parent_owner
                and (out.lstat().st_dev, out.lstat().st_ino, out.lstat().st_mode) == directory_owner,
                'Original proposal directory changed.')
        for (destination, owner, original_parents), (_, raw) in zip(owned, sorted(outputs.items())):
            measured = direct(destination)
            require(measured[:4] == owner and measured[-1] == original_parents
                    and destination.read_bytes() == raw and direct(destination) == measured,
                    'Original proposal final identity changed.')
        print(json.dumps({'status': 'proposal_complete_not_installed', 'output': str(out),
                          'counts': plan['counts'], 'files': plan['proposed_files']}))
    except BaseException:
        for destination, owner, original_parents in reversed(owned):
            try:
                measured = direct(destination)
                if measured[:4] == owner and measured[-1] == original_parents:
                    destination.unlink()
            except (OSError, ValueError):
                pass
        raise


if __name__ == '__main__':
    main()
