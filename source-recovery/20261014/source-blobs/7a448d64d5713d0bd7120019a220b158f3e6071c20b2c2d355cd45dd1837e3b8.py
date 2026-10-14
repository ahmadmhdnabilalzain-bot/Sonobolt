"""Stdlib source/metadata audit only; never import target modules."""
import ast
import hashlib
import json
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / 'development/artbeat-timing-diagnostic-extent-candidate/implementation'
OLD = ROOT / 'development/artbeat-timing-diagnostic-candidate/implementation'
OUT = Path(__file__).with_name('REVIEW.json')

def stamp(p):
    s = p.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not p.is_symlink()
    assert p.resolve() == p
    parents = []
    for a in p.parents:
        v = a.lstat()
        assert stat.S_ISDIR(v.st_mode) and not a.is_symlink() and a.resolve() == a
        parents.append((str(a), v.st_dev, v.st_ino, v.st_mode))
    return ((s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
             s.st_mtime_ns, s.st_ctime_ns), tuple(parents))

ledger = {}
buffers = {}
def read(p):
    if p in buffers:
        assert stamp(p) == ledger[p]
        return buffers[p]
    before = stamp(p)
    raw = p.read_bytes()
    assert len(raw) == before[0][4] and stamp(p) == before
    ledger[p] = before
    buffers[p] = raw
    return raw

def ref(p):
    raw = read(p)
    return {'path': p.relative_to(ROOT).as_posix(), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}

def verify(row):
    assert not Path(row['path']).is_absolute() and '..' not in Path(row['path']).parts
    p = ROOT / row['path']
    assert ref(p) == {k: row[k] for k in ('path', 'bytes', 'sha256')}

freeze = json.loads(read(HERE / 'SOURCE-EXTENT-FREEZE.json'))
assert ref(HERE / 'SOURCE-EXTENT-FREEZE.json')['sha256'] == 'd87ca6dc9e5467142e617250f85288d19668d6bb474029134099e2cd689202d7'
rows = freeze['owned'] + freeze['external']
assert len(rows) == len({r['path'] for r in rows}) == 411
assert len(freeze['owned']) == 71 and len(freeze['external']) == 340
for row in rows:
    verify(row)
aggregate = sum(r['bytes'] for r in rows)
assert aggregate == 20604907
assert aggregate + len(read(HERE / 'SOURCE-EXTENT-FREEZE.json')) < 64 * 1024 * 1024

prior = json.loads(read(OLD / 'SOURCE-SUCCESSOR-FREEZE.json'))
for row in prior['owned'] + prior['external']:
    verify(row)
preserved = json.loads(read(HERE / 'frozen-attempted333/MANIFEST.json'))
assert len(preserved['members']) == 40
for row in preserved['members']:
    assert read(ROOT / row['original']) == read(ROOT / row['archive'])
    assert len(read(ROOT / row['archive'])) == row['bytes']
    assert hashlib.sha256(read(ROOT / row['archive'])).hexdigest() == row['sha256']

for name in ('run_diagnostic.py', 'measure_diagnostic.py', 'assessment_core.py',
             'authority.py', 'bar_audit.py', 'original-measure_b03.py.txt'):
    assert read(HERE / name) == read(OLD / name)
new_core = read(HERE / 'diagnostic_core.py')
old_core = read(OLD / 'diagnostic_core.py')
new_expression = b"len(beat) != 1 + logits['actual_analysis_samples']//441"
assert new_core.count(new_expression) == 1
assert new_core.replace(new_expression, b'len(beat) != (frames+881)//882') == old_core

def functions(raw):
    tree = ast.parse(raw)
    return tree, {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
new_tree, nf = functions(read(HERE / 'test_timing_controls.py'))
old_tree, of = functions(read(OLD / 'test_timing_controls.py'))
assert nf.keys() == of.keys()
changed = []
for name in nf:
    if ast.dump(nf[name], include_attributes=False) != ast.dump(of[name], include_attributes=False):
        changed.append(name)
assert changed == ['test_D4_native_clock_and_source']
a, b = nf[changed[0]], of[changed[0]]
assert ast.dump(a.args) == ast.dump(b.args)
assert [ast.dump(n) for n in a.decorator_list] == [ast.dump(n) for n in b.decorator_list]
assert [ast.dump(n) for n in a.body[:len(b.body)]] == [ast.dump(n) for n in b.body]
assert len(a.body) > len(b.body)
# Compare all top-level statements other than the single intentionally extended function.
assert [ast.dump(n) for n in new_tree.body if n is not a] == [ast.dump(n) for n in old_tree.body if n is not b]
tests = [n for n in nf if n.startswith('test_')]
assert len(tests) == 8
assert not any(nf[name].decorator_list for name in tests)

origin = json.loads(read(HERE / 'SOURCE-ORIGIN.json'))
assert origin['schema'] == 'artbeat-timing-diagnostic-source-origin-v1'
assert origin['source_members'] == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
assert origin['test_members'] == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').glob('test_*.py'))
assert len(origin['source_members']) == 114 and len(origin['test_members']) == 125
for name, row in origin['files'].items():
    assert name == row['path']
    verify(row)
assert set(origin['source_members'] + origin['test_members']) <= set(origin['files'])
for name in ('test_timing_controls.py', 'diagnostic_core.py', 'assessment_core.py',
             'bar_audit.py', 'authority.py', 'measure_diagnostic.py', 'original-measure_b03.py.txt'):
    assert (HERE / name).relative_to(ROOT).as_posix() in origin['files']
assert (HERE / 'SOURCE-ORIGIN.json').relative_to(ROOT).as_posix() not in origin['files']

control = json.loads(read(HERE / 'CONTROL-MANIFEST.json'))
testpath = (HERE / 'test_timing_controls.py').relative_to(ROOT).as_posix()
expected_argv = ['.venv/bin/python', '-B', 'scripts/run_guarded_check.py',
                 '--minimum-launch-mib', '1536', '--', '.venv/bin/python', '-B',
                 '-m', 'pytest', testpath, '-q',
                 '--junitxml=.runtime/cloud-reports/artbeat-timing-diagnostic-extent-controls-tests.xml']
assert control['argv'] == expected_argv
assert control['case_ids'] == [testpath + '::' + n for n in tests]
assert control['junit_identities'] == [{'classname': testpath[:-3].replace('/', '.'), 'name': n} for n in tests]
assert control['limits'] == {'available_floor_mib': 256, 'deadline_seconds': 600,
                             'minimum_launch_mib': 1536, 'process_tree_mib': 3072}
assert control['environment'] == {'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONPATH': 'src'}
assert control['test_reference'] == ref(HERE / 'test_timing_controls.py')
assert not (ROOT / '.runtime/cloud-reports/artbeat-timing-diagnostic-extent-controls-tests.xml').exists()
assert freeze['runtime_admission_reference'] is None

compiled = []
for p, raw in list(buffers.items()):
    if p.suffix == '.py' and (p.is_relative_to(HERE) or p.is_relative_to(OLD)):
        compile(ast.parse(raw, filename=str(p)), str(p), 'exec')
        compiled.append(p.relative_to(ROOT).as_posix())
for p, raw in buffers.items():
    assert stamp(p) == ledger[p] and p.read_bytes() == raw

record = {
    'schema': 'timing-extent411-independent-source-review-v1',
    'status': 'CLEAR_source_setup_only_actual_eight_controls_pending',
    'freeze': ref(HERE / 'SOURCE-EXTENT-FREEZE.json'),
    'control_manifest': ref(HERE / 'CONTROL-MANIFEST.json'),
    'core': ref(HERE / 'diagnostic_core.py'),
    'test': ref(HERE / 'test_timing_controls.py'),
    'checked_freeze_rows': 411, 'owned': 71, 'external': 340,
    'declared_member_bytes': aggregate, 'old333_live_reproof': True,
    'archived_original_buffers': 40,
    'exact_core_delta': {'old': 'len(beat) != (frames+881)//882', 'new': new_expression.decode()},
    'test_ast_delta': 'Only D4 additive; every original D4 statement remains an exact AST prefix; all other functions/top-level statements exact',
    'source_members': 114, 'test_members': 125,
    'source_origin_fixture_compatible': True,
    'control_argv': expected_argv, 'case_ids': control['case_ids'],
    'limits': control['limits'], 'environment': control['environment'],
    'new_xml_absent_locally': True,
    'producer_derivation_review': ref(ROOT / '.runtime/timing-producer-extent-independent-source-review/REVIEW.json'),
    'shape_controls_source_review': 'Pinned LogMelSpect/2.8 origins and settings; synthetic analysis buffers for exact-hop/nonmultiple/odd lengths, paired 50/52-vector refusal; no resampling/learned-forward claim',
    'frame_table': [{'native_frames': n, 'analysis_samples': (n+1)//2, 'centered_extent': 1+((n+1)//2)//441} for n in (44100,44102,44099,44101,771750)],
    'unchanged_executable_relocation': True,
    'runtime_activation': 'null reference; old557f is historical and does not admit new paths; fresh runtime required before actual diagnostic',
    'compiled_source_paths': compiled,
    'original_meaningful_local_stamp_and_bytes_pre_post': True,
    'no_execution': ['target imports', 'tests', 'media/model/CSV/logit arrays', 'cloud', 'Git mutation'],
    'scope_limits': 'Static setup/source review, not actual controls/diagnosis/provider eligibility. Prior test author reviews only the newly authored D4 delta and fixture origin seams; no independent validation claim for own original D1-D8 oracles.'
}
OUT.parent.mkdir(exist_ok=True)
with OUT.open('xb') as stream:
    stream.write((json.dumps(record, indent=2, sort_keys=True) + '\n').encode())
print(json.dumps(ref(OUT), sort_keys=True))
