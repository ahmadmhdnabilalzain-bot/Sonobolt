"""Finish the fixed source-only association in the owned proposal tree."""
import ast
import hashlib
import json
from pathlib import Path
import stat

ROOT = Path.cwd()
OUT = ROOT / 'development/ci-current116-fixture-admission-repair-successor'
CI = 'development/pyin-production-ci-candidate/'
held = {}


def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not path.is_symlink()
    parents = []
    for p in path.parents:
        r = p.lstat()
        assert stat.S_ISDIR(r.st_mode) and not p.is_symlink()
        parents.append((str(p), r.st_dev, r.st_ino, r.st_mode))
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, tuple(parents))


def read(name):
    path = ROOT / name
    s = stamp(path)
    raw = path.read_bytes()
    assert stamp(path) == s
    if name in held:
        assert held[name] == (s, raw)
    held[name] = (s, raw)
    return raw


def ref(name, raw):
    return {'path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(d):
    return (json.dumps(d, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)+'\n').encode()


def write(name, raw):
    p = OUT/name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(raw)
    assert p.read_bytes() == raw


def main():
    proposal_name = OUT.relative_to(ROOT).as_posix()+'/PROPOSAL.json'
    proposal_raw = read(proposal_name)
    assert len(proposal_raw) == 19181
    assert hashlib.sha256(proposal_raw).hexdigest() == '1c6cccd06a42eac964f695cf510422d87c02282ec7ff03dbfaacbfb0a8257017'
    proposal = json.loads(proposal_raw)
    refs = proposal['active_refs']
    assert len(refs) == 9 and len({r['path'] for r in refs}) == 9
    for r in refs:
        raw = read(OUT.relative_to(ROOT).as_posix()+'/proposed/'+r['path'])
        assert ref(r['path'], raw) == r
    files = {name: read(CI+name) for name in
             ['qualify.py', 'POLICY.json', 'CONTROL-SOURCE-ORIGIN.json', 'discover_and_qualify.py']}
    for name, raw in files.items():
        original_copy = OUT / ('originals/'+CI+name)
        assert original_copy.read_bytes() == raw

    old = files['qualify.py']
    before = (b"    new_refs = (pyin['test_files'] + [pyin['source_origin_reference'], pyin['current_source_association_reference']]\n"
              b"                + software['test_files'] + [software['source_origin_reference']])")
    assert old.count(before) == 1
    paths = [r['path'] for r in refs]
    insertion = (
        "    fixtures = policy.get('current_fixture_source_admissions', {})\n"
        "    fixture_paths = [\n"
        + ''.join('        '+repr(path)+',\n' for path in paths)
        + "    ]\n"
        "    require(set(fixtures) == {'status', 'references'}\n"
        "            and fixtures.get('status') == 'reviewed_exact_current_source'\n"
        "            and isinstance(fixtures.get('references'), list)\n"
        "            and all(isinstance(row, dict) and set(row) == {'path', 'bytes', 'sha256'}\n"
        "                    for row in fixtures['references'])\n"
        "            and [row['path'] for row in fixtures['references']] == fixture_paths,\n"
        "            'Exact current116 fixture publication is not sealed.')\n"
        "    new_refs = (pyin['test_files'] + [pyin['source_origin_reference'], pyin['current_source_association_reference']]\n"
        "                + software['test_files'] + [software['source_origin_reference']]\n"
        "                + fixtures['references'])"
    ).encode()
    qualifier = old.replace(before, insertion)
    ast.parse(qualifier)
    old_ast = {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(old).body
               if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    new_ast = {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(qualifier).body
               if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    assert set(new_ast) == set(old_ast)
    assert [name for name in old_ast if old_ast[name] != new_ast[name]] == ['sources_from_git']
    assert qualifier.replace(insertion, before) == old
    q_ref = ref(CI+'qualify.py', qualifier)

    origin = json.loads(files['CONTROL-SOURCE-ORIGIN.json'])
    origin_before = json.loads(files['CONTROL-SOURCE-ORIGIN.json'])
    assert len(origin['files']) == 244
    rows = [r for r in origin['files'] if r['path'] == CI+'qualify.py']
    assert len(rows) == 1 and rows[0] == ref(CI+'qualify.py', old)
    origin['files'][origin['files'].index(rows[0])] = q_ref
    assert [r for r in origin['files'] if r['path'] != CI+'qualify.py'] == [
        r for r in origin_before['files'] if r['path'] != CI+'qualify.py']
    origin_raw = encoded(origin)
    origin_ref = ref(CI+'CONTROL-SOURCE-ORIGIN.json', origin_raw)

    policy = json.loads(files['POLICY.json'])
    policy_before = json.loads(files['POLICY.json'])
    assert 'current_fixture_source_admissions' not in policy
    policy['current_ci_software_controls']['source_origin_reference'] = origin_ref
    policy['current_fixture_source_admissions'] = {'status':'reviewed_exact_current_source',
                                                 'references': refs}
    policy_raw = encoded(policy)
    restored = json.loads(policy_raw)
    del restored['current_fixture_source_admissions']
    restored['current_ci_software_controls']['source_origin_reference'] = policy_before[
        'current_ci_software_controls']['source_origin_reference']
    assert restored == policy_before
    policy_ref = ref(CI+'POLICY.json', policy_raw)

    bootstrap = files['discover_and_qualify.py']
    for old_sha, new_sha in [(hashlib.sha256(old).hexdigest(), q_ref['sha256']),
                             (hashlib.sha256(files['POLICY.json']).hexdigest(), policy_ref['sha256'])]:
        assert bootstrap.count(old_sha.encode()) == 1
        bootstrap = bootstrap.replace(old_sha.encode(), new_sha.encode())
    ast.parse(bootstrap)
    old_functions = [ast.dump(n, include_attributes=False) for n in ast.parse(files['discover_and_qualify.py']).body
                     if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    new_functions = [ast.dump(n, include_attributes=False) for n in ast.parse(bootstrap).body
                     if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    assert new_functions == old_functions
    updates = {'qualify.py':qualifier,'CONTROL-SOURCE-ORIGIN.json':origin_raw,
               'POLICY.json':policy_raw,'discover_and_qualify.py':bootstrap}
    for name, raw in updates.items():
        write('proposed/'+CI+name, raw)

    diagnosis_name = '.runtime/ci-0d85-failed-independent/FAILED-JOB-DIAGNOSIS.json'
    diagnosis = read(diagnosis_name)
    assert len(diagnosis) == 6986 and hashlib.sha256(diagnosis).hexdigest() == '7f081d61dc9e4e14f1e76ee6e29bd7825e5bce267cbd0a0409c9e2dc829aef20'
    write('literal_failed_run/FAILED-JOB-DIAGNOSIS.json', diagnosis)
    active_refs = refs + [ref(CI+name, raw) for name,raw in updates.items()]
    for name, (s, raw) in held.items():
        assert stamp(ROOT/name) == s and (ROOT/name).read_bytes() == raw and stamp(ROOT/name) == s
    association = {
        'schema':'ci-current116-fixture-bootstrap-association-proposal-v1',
        'status':'source_only_pending_independent_review_not_installed_not_executed',
        'source_proposal_reference':ref(proposal_name, proposal_raw),
        'original_failed_run_diagnosis':ref(diagnosis_name, diagnosis),
        'literal_diagnosis_copy':ref(OUT.relative_to(ROOT).as_posix()+'/literal_failed_run/FAILED-JOB-DIAGNOSIS.json', diagnosis),
        'prospective_installation_rows':active_refs,
        'preserved_ci_originals':[ref(CI+name,raw) for name,raw in files.items()],
        'structural_checks':{
            'qualifier_only_sources_from_git_ast_changed':True,
            'qualifier_exact_reverse_bytes':True,
            'bootstrap_all_function_class_asts_unchanged':True,
            'control_origin_244_rows_only_qualifier_identity_changed':True,
            'policy_only_nine_fixture_refs_and_control_origin_reference_changed':True,
            'all_prior_case_counts_exclusions_scopes_native_replay_gate_fields_unchanged':True,
        },
        'installation_order':'Root only after source review: four fixture helpers, five new metadata leaves, qualifier, control origin, policy, bootstrap. Verify all thirteen exact buffers before creating next source commit.',
        'required_verification':'Fresh exact-SHA all nine selected jobs and Verified integration. No previous job/test outcome is inherited.',
        'claims':{'fixture_pass':False,'ci_pass':False,'clock_activation':False,'merge_clearance':False},
    }
    body = encoded(association)
    write('BOOTSTRAP-ASSOCIATION.json',body)
    print(json.dumps(ref(OUT.relative_to(ROOT).as_posix()+'/BOOTSTRAP-ASSOCIATION.json',body)))
    for r in active_refs[-4:]:
        print(json.dumps(r))


if __name__ == '__main__':
    main()
