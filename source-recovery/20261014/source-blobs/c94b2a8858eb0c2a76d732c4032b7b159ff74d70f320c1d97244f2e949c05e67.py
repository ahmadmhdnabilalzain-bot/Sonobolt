"""One-use stdlib source preparation; no project imports or numerical work."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, raw):
    if path.exists():
        assert path.read_bytes() == raw
        return
    with path.open('xb') as stream:
        stream.write(raw)
    assert path.read_bytes() == raw


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def main():
    originals = HERE / 'originals'; originals.mkdir(exist_ok=True)
    authority_names = set()
    changed = {}
    expected = {'src/djai/' + name + '.py' for name in
                ('automatic_analysis', 'jobs', 'set_planner', 'cut_boundaries', 'audio')}
    for family in ('transition-diagnostic', 'publisher-reference'):
        origin = ROOT / 'development' / ('jam-alt-' + family + '-candidate')
        raw = (origin / 'SOURCE-PINS.json').read_bytes()
        save(originals / (family + '-SOURCE-PINS.json'), raw)
        data = json.loads(raw); original_names = set(data['files'])
        mismatches = []
        for name, row in data['files'].items():
            authority_names.add(name)
            current = pin(ROOT / name)
            if current != row:
                mismatches.append(name)
                changed[name] = {'original': row, 'current': current}
                data['files'][name] = current
        assert set(mismatches) == expected
        assert set(data['files']) == original_names
        data['status'] = 'explicit_current_software_fixture_source_snapshot_not_music_attestation'
        save(HERE / (family + '-SOURCE-PINS.json'), encoded(data))
        harness = (origin / 'harness.py').read_bytes()
        save(originals / (family + '-harness.py.txt'), harness)
        old = harness.decode('utf-8')
        replacement = ("ROOT = Path(__file__).resolve().parents[2]\n"
                       "CURRENT_FIXTURE_FAMILY = '" + family + "'\n"
                       "HERE = ROOT / 'development' / 'jam-alt-" + family + "-candidate'\n"
                       "from current_fixture_admission import prepare_current_fixture")
        text = old.replace('HERE = Path(__file__).resolve().parent\nROOT = HERE.parents[1]', replacement)
        text = text.replace('def connected(tmp_path, monkeypatch):\n',
                            'def connected(tmp_path, monkeypatch):\n'
                            '    prepare_current_fixture(tmp_path, monkeypatch, globals())\n')
        line = "    module = load('_jam_transition_driver_' + tmp_path.name.replace('-', '_'), 'driver_candidate.py')\n"
        text = text.replace(line, line + '    module.ROOT = ROOT\n')
        assert text != old
        before = {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(old).body
                  if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        after = {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(text).body
                 if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        assert {n for n in before if before[n] != after[n]} == {'connected'}
        b = next(n for n in ast.parse(old).body if isinstance(n, ast.FunctionDef) and n.name == 'connected')
        a = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == 'connected')
        a.body.pop(0)
        a.body = [n for n in a.body if not (isinstance(n, ast.Assign) and
                  ast.dump(n.targets[0], include_attributes=False) ==
                  "Attribute(value=Name(id='module', ctx=Load()), attr='ROOT', ctx=Store())")]
        assert ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False)
        save(HERE / (family + '-harness.py'), text.encode())
        for name in ('harness.py', 'SOURCE-PINS.json', 'driver_candidate.py', 'scorer_candidate.py', 'FIXED-PROTOCOL.json'):
            authority_names.add((origin / name).relative_to(ROOT).as_posix())
        if family == 'publisher-reference':
            authority_names.add((origin / 'publisher_reference.py').relative_to(ROOT).as_posix())
    workflow = (ROOT / '.github/workflows/verify.yml').read_text(encoding='utf-8')
    section = workflow.split('name: Verify connected producer, line timing and launcher', 1)[1]
    section = section.split('- name: Preserve connected candidate outcomes', 1)[0]
    tests = [line.strip() for line in section.splitlines() if line.strip().startswith('development/')]
    assert len(tests) == 17
    authority_names.update(tests)
    production = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    assert len(production) == 114
    authority_names.update(production)
    authority_names.add('.github/workflows/verify.yml')
    source = {'schema': 'explicit-current-connected-software-source-origin-v1',
              'commit': '244e6a230a08e81bb8258d24f2c6fea733f8d1cc',
              'production_members': production, 'selected_test_files': tests,
              'known_five_row_changes': changed,
              'files': {n: pin(ROOT / n) for n in sorted(authority_names)}}
    save(HERE / 'SOURCE-ORIGIN.json', encoded(source))
    save(HERE / 'SELECTED-SCOPE.txt', ('\n'.join(tests) + '\n').encode())
    print(json.dumps({'selected_test_files': len(tests), 'production_members': len(production),
                      'source_authorities': len(authority_names)}))


if __name__ == '__main__':
    main()
