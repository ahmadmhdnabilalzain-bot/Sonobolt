"""One-use, source-only proposal; no active source or Git writes."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import stat

ROOT = Path.cwd()
OUT = ROOT / 'development/ci-current116-fixture-admission-repair-candidate'
FAMILIES = ['ci-connected-stems25-current-candidate',
            'ci-selector-stems25-current-candidate',
            'ci-arabic-stems25-current-candidate']
held = {}


def physical(path):
    value = path.lstat()
    assert stat.S_ISREG(value.st_mode) and value.st_nlink == 1 and not path.is_symlink()
    parents = []
    for parent in path.parents:
        row = parent.lstat()
        assert stat.S_ISDIR(row.st_mode) and not parent.is_symlink()
        parents.append((str(parent), row.st_dev, row.st_ino, row.st_mode))
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, tuple(parents))


def read(name):
    path = ROOT / name
    before = physical(path)
    raw = path.read_bytes()
    assert physical(path) == before
    if name in held:
        assert held[name] == (before, raw)
    else:
        held[name] = (before, raw)
    return raw


def ref(name, raw):
    return {'path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(data):
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False,
                       allow_nan=False) + '\n').encode()


def write(relative, raw):
    path = OUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
    assert path.read_bytes() == raw


def replace(raw, before, after, count):
    assert raw.count(before) == count, (before, raw.count(before), count)
    return raw.replace(before, after)


def main():
    assert not OUT.exists()
    OUT.mkdir()
    source = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert len(source) == 116 and len(tests) == 125
    active = {}
    changes = []
    originals = []
    for family in FAMILIES:
        base = 'development/' + family + '/'
        original_name = base + 'SOURCE-ORIGIN.json'
        original_raw = read(original_name)
        origin = json.loads(original_raw)
        assert len(origin['production_members']) == 114
        assert len(origin['permanent_test_members']) == 125
        originals.append(original_name)
        if family == FAMILIES[0]:
            for name in ('current_fixture_admission.py', 'current_admission_plugin.py'):
                target = base + name
                old = read(target)
                new = replace(old, b"'SOURCE-ORIGIN.json'", b"'CURRENT-SOURCE-ORIGIN.json'",
                              1 if name == 'current_fixture_admission.py' else 2)
                if name == 'current_fixture_admission.py':
                    new = replace(new, b"family + '-SOURCE-PINS.json'",
                                  b"family + '-CURRENT-SOURCE-PINS.json'", 2)
                    # Historical lookup must remain the exact original manifest.
                    new = replace(new, b"'originals' / (family + '-CURRENT-SOURCE-PINS.json')",
                                  b"'originals' / (family + '-SOURCE-PINS.json')", 1)
                active[target] = new
                originals.append(target)
            for role in ('transition-diagnostic', 'publisher-reference'):
                pin_name = base + role + '-SOURCE-PINS.json'
                data = json.loads(read(pin_name)); originals.append(pin_name)
                differing = []
                for name, row in data['files'].items():
                    current = ref(name, read(name))
                    if {k: current[k] for k in ('bytes', 'sha256')} != row:
                        differing.append(name)
                        assert name == 'src/djai/automatic_analysis.py'
                        data['files'][name] = {k: current[k] for k in ('bytes', 'sha256')}
                assert differing == ['src/djai/automatic_analysis.py']
                active[base + role + '-CURRENT-SOURCE-PINS.json'] = encoded(data)
                changes.append({'historical_pin': ref(pin_name, held[pin_name][1]),
                                'new_pin_path': base + role + '-CURRENT-SOURCE-PINS.json',
                                'changed_rows': differing})
        else:
            target = base + 'conftest.py'
            old = read(target); originals.append(target)
            new = replace(old, b"'SOURCE-ORIGIN.json'", b"'CURRENT-SOURCE-ORIGIN.json'",
                          2 if family == FAMILIES[1] else 1)
            if family == FAMILIES[1]:
                new = replace(new, b'len(source) != 114', b'len(source) != 116', 1)
                new = replace(new, b'Current114/125', b'Current116/125', 1)
            active[target] = new

    expected_changed = {'src/djai/automatic_analysis.py', 'src/djai/mix_controller.py',
                        'src/djai/pitch_tracking.py', 'src/djai/pitch_worker.py',
                        'src/djai/turbo_int8_model.py', 'src/djai/turbo_lyric_model.py',
                        'tests/test_turbo_int8_model.py', 'tests/test_turbo_lyric_model.py'}
    for family in FAMILIES:
        base = 'development/' + family + '/'
        original_name = base + 'SOURCE-ORIGIN.json'
        original_raw = read(original_name)
        origin = json.loads(original_raw)
        original_files = copy.deepcopy(origin['files'])
        changed = []
        for name, row in original_files.items():
            raw = active.get(name)
            if raw is None:
                raw = read(name)
            current = ref(name, raw)
            if {k: current[k] for k in ('bytes', 'sha256')} != row:
                changed.append(name)
                assert name in expected_changed or name in active
            origin['files'][name] = {k: current[k] for k in ('bytes', 'sha256')}
        assert set(changed) - set(active) == expected_changed
        added = sorted(set(source) - set(origin['production_members']))
        assert added == ['src/djai/_pyin_exact_viterbi.py', 'src/djai/_pyin_frontend.py']
        for name in added:
            current = ref(name, read(name))
            origin['files'][name] = {k: current[k] for k in ('bytes', 'sha256')}
        if family == FAMILIES[0]:
            for role in ('transition-diagnostic', 'publisher-reference'):
                name = base + role + '-CURRENT-SOURCE-PINS.json'
                current = ref(name, active[name])
                origin['files'][name] = {k: current[k] for k in ('bytes', 'sha256')}
        origin['production_members'] = source
        origin['permanent_test_members'] = tests
        origin['scope'] = ('Prospective exact current116/permanent125/explicit fixture leaves. '
                           'Historical114 origin remains literal. No execution or acceptance claim.')
        origin['historical_source_origin_reference'] = ref(original_name, original_raw)
        origin['clock_activation'] = False
        origin['merge_clearance'] = False
        active[base + 'CURRENT-SOURCE-ORIGIN.json'] = encoded(origin)
        changes.append({'historical_origin': ref(original_name, original_raw),
                        'new_origin_path': base + 'CURRENT-SOURCE-ORIGIN.json',
                        'changed_rows': sorted(changed), 'added_production_rows': added,
                        'selected_nodeids_unchanged': family == FAMILIES[0]})

    for name, raw in active.items():
        if name.endswith('.py'):
            ast.parse(raw)
        write('proposed/' + name, raw)
    for name in sorted(set(originals)):
        write('originals/' + name, read(name))
    assert source == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    assert tests == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    for name, (before, raw) in held.items():
        assert physical(ROOT/name) == before and (ROOT/name).read_bytes() == raw
        assert physical(ROOT/name) == before
    proposal = {
        'schema': 'ci-current116-fixture-admission-repair-proposal-v1',
        'status': 'source_only_not_installed_not_executed',
        'failed_head_sha': '0d85cb43811025c25a652d27e90c8fb9450e1176',
        'failed_selected_run_id': 38017228956,
        'production_members': source, 'permanent_test_members': tests,
        'active_refs': [ref(name, raw) for name, raw in sorted(active.items())],
        'historical_originals': [ref(name, held[name][1]) for name in sorted(set(originals))],
        'changes': changes,
        'bootstrap_publication_plan': {
            'pending_root_review': True,
            'policy_new_field': 'current_fixture_source_admissions',
            'exact_refs': [ref(name, raw) for name, raw in sorted(active.items())],
            'qualifier_change': 'Add the nine fixed refs to existing sources_from_git committed-byte proof.',
            'dependent_updates': ['CONTROL-SOURCE-ORIGIN qualifier row',
                                  'POLICY control-origin reference and nine active refs',
                                  'discover_and_qualify ORIGINAL_SHA and POLICY_SHA'],
            'adjacent520_and_four_scope_counts_change': False,
            'workflow_selection_counts_change': False,
        },
        'claims': {'fixture_pass': False, 'ci_pass': False, 'clock_activation': False,
                   'merge_clearance': False},
    }
    write('PROPOSAL.json', encoded(proposal))
    print(json.dumps(ref('development/ci-current116-fixture-admission-repair-candidate/PROPOSAL.json',
                         encoded(proposal))))
    print('active refs', len(active), 'original buffers', len(set(originals)),
          'input proofs', len(held))


if __name__ == '__main__':
    main()
