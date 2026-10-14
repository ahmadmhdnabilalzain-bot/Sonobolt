"""Stdlib-only qualification of retained original42 XML, guard and source metadata."""
import ast
import hashlib
import itertools
import json
import os
from pathlib import Path
import stat
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
CLOUD = '/workspaces/djai-engine/'
held = []

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not path.is_symlink()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def read(name):
    path = ROOT/name
    first = stamp(path)
    with path.open('rb') as stream:
        s = os.fstat(stream.fileno())
        assert (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns) == first[:6]
        raw = stream.read()
        s = os.fstat(stream.fileno())
        assert (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns) == first[:6]
    assert stamp(path) == first
    held.append((path, first, raw))
    return raw

def ref(name, raw):
    return {'path': name, 'bytes': len(raw), 'sha256': digest(raw)}

manifest_name = '.runtime/tmp-volume-verification-preparation/TECHNIQUE42-COMMAND-MANIFEST.json'
manifest_raw = read(manifest_name)
assert (len(manifest_raw), digest(manifest_raw)) == (8675, '6f559d54c4aab864a72ebcc5193cfedaafeb9e49174431f4c233c5ab286125ac')
manifest = json.loads(manifest_raw)
paths = {suffix: '.runtime/TECHNIQUE42-TMP-'+suffix for suffix in ('RESULT.json','STDOUT.txt','STDERR.txt','TESTS.xml')}
buffers = {suffix: read(path) for suffix, path in paths.items()}
guard = json.loads(buffers['RESULT.json'])
assert guard['status'] == 'complete' and guard['returncode'] == 0
assert guard['source_inventory_unchanged'] is True
assert guard['stdout_sha256'] == digest(buffers['STDOUT.txt']) == '3da872af66d8c247b1a1ecb30dd0f0eeeefab2e27850a5618a50f086d2c1d5fa'
assert guard['stderr_sha256'] == digest(buffers['STDERR.txt']) and buffers['STDERR.txt'] == b''
assert guard['output_directory'] == '/tmp/djai-guarded-verification/guarded-75a90c2c452f43d0bcbff1bd1f6adb62'
assert guard['limits'] == {'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536}
assert 0 < guard['elapsed_seconds'] < 600 and 0 < guard['peak_process_tree_rss_mib'] < 3072
assert guard['minimum_sampled_available_memory_mib'] >= 256
assert guard['command'][0] == '.venv/bin/python'
assert [CLOUD + guard['command'][0], *guard['command'][1:]] == manifest['command']
guard_name = '.runtime/run_guarded_check_tmp.py'
guard_raw = read(guard_name)
assert (len(guard_raw),digest(guard_raw)) == (5784,'3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd')
origin_ref = manifest['current_origin_reference']
origin_raw = read(origin_ref['path'])
assert (len(origin_raw),digest(origin_raw)) == (origin_ref['bytes'],origin_ref['sha256'])
assert read('development/ci-selector-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json') == origin_raw
origin = json.loads(origin_raw)
assert len(origin['files']) == 247
for name, row in origin['files'].items():
    raw = read(name)
    assert (len(raw),digest(raw)) == (row['bytes'],row['sha256'])
sources = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
assert len(sources) == 116 and sources == origin['production_members']
assert len(tests) == 126 and tests == origin['permanent_test_members']
assert set(origin['files']) == set(sources + tests + origin['required_fixture_leaves'])
assert guard['source_hashes_at_launch'] == {CLOUD+p: origin['files'][p]['sha256'] for p in sources}
assert origin['files']['src/djai/automatic_analysis.py'] == {'bytes':77008,'sha256':'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb'}
expected = []
by_file = {}
for declared in manifest['declared_case_functions']:
    filename, function = declared['path'], declared['function']
    parsed = ast.parse(read(filename))
    matches = [n for n in parsed.body if isinstance(n,ast.FunctionDef) and n.name == function]
    assert len(matches) == 1
    groups = []
    for decorator in reversed(matches[0].decorator_list):
        assert isinstance(decorator,ast.Call) and ast.unparse(decorator.func) == 'pytest.mark.parametrize'
        assert not decorator.keywords and len(decorator.args) == 2
        parameter_names = ast.literal_eval(decorator.args[0]).split(',')
        literal_rows = ast.literal_eval(decorator.args[1])
        ids = []
        for index, value in enumerate(literal_rows):
            values = (value,) if len(parameter_names) == 1 else value
            assert len(values) == len(parameter_names)
            pieces = [str(v) if type(v) in (str,int,bool,float) else parameter_names[i] + str(index)
                      for i,v in enumerate(values)]
            ids.append('-'.join(pieces))
        groups.append(ids)
    names = [function+'['+'-'.join(parts)+']' for parts in itertools.product(*groups)] if groups else [function]
    assert len(names) == declared['parameter_case_count']
    classname = filename[:-3].replace('/','.')
    expected.extend((classname,name) for name in names)
    by_file[filename] = by_file.get(filename,0) + len(names)
assert len(expected) == len(set(expected)) == 42 and by_file == manifest['expected_by_file']
xml = ET.fromstring(buffers['TESTS.xml'])
suites = list(xml.iter('testsuite'))
assert len(suites) == 1
assert {k:suites[0].get(k) for k in ('tests','errors','failures','skipped')} == {'tests':'42','errors':'0','failures':'0','skipped':'0'}
actual = list(xml.iter('testcase'))
assert [(c.get('classname'),c.get('name')) for c in actual] == expected
assert all(not list(c) for c in actual)
assert b'42 passed' in buffers['STDOUT.txt']
review_name = '.runtime/tmp-volume-verification-independent/REVIEW.json'
review_raw = read(review_name)
records = {}
for suffix, cloud_name in [('RESULT.json','result.json'),('STDOUT.txt','stdout.txt'),('STDERR.txt','stderr.txt')]:
    records[cloud_name] = ref(guard['output_directory']+'/'+cloud_name,buffers[suffix])
records['tests.xml'] = ref(manifest['one_use']['junit'],buffers['TESTS.xml'])
report = {'schema':'technique-current247-tmp-forty-two-controls-qualified-v1',
    'status':'qualified_actual_selected_forty_two_controls_only',
    'reviewer':'audio_features',
    'outcome':{'counts':{'passed':42,'failed':0,'errors':0,'skipped':0},'returncode':0,
        'guard_id':'75a90c2c452f43d0bcbff1bd1f6adb62','elapsed_seconds':guard['elapsed_seconds'],
        'pytest_xml_seconds':float(suites[0].get('time')),'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],
        'minimum_sampled_available_memory_mib':guard['minimum_sampled_available_memory_mib']},
    'limits':guard['limits'],'original_cloud_records':records,
    'local_original_copies':{suffix:ref(paths[suffix],buffers[suffix]) for suffix in paths},
    'command_manifest_reference':ref(manifest_name,manifest_raw),'guard_source_reference':ref(guard_name,guard_raw),
    'source_setup_review_reference':ref(review_name,review_raw),'current_origin_reference':origin_ref,
    'source_audit':{'current_origin_rows':247,'production_members':116,'permanent_test_members':126,
        'all_current_rows_local_hashes_and_stamps_before_after_match':True,'producer_source116_launch_matches':True,
        'producer_source_inventory_unchanged':True,'automatic_analysis_stays_original77008':True,
        'scope':'Copied original guard confirms producer postinventory; local metadata/source audit does not reprove Linux physical ownership.'},
    'case_association':{'method':'Exact XML sequence compared to literal AST parametrize values, reversed stacked decorator order and standard scalar/parameter-name IDs; no target module import.',
        'by_file':by_file,'exact_cases':[{'classname':c,'name':n} for c,n in expected]},
    'command_association':{'observed':guard['command'],'prospective':manifest['command'],
        'difference':'Only child Python spelling .venv/bin/python versus absolute /workspaces/djai-engine/.venv/bin/python; root-cwd resolution recorded separately, no literal argv equality claim.',
        'root_attributed_environment':'DJAI_LINKED_GENUINE_METADATA=1, DJAI_TECHNIQUES_REAL=1 and TMPDIR=/tmp/djai-guarded-temp supplied by root. Original guard records no complete environment snapshot.',
        'CPU2':'Pinned guard assigns OMP/MKL/OPENBLAS_NUM_THREADS=2; not a kernel CPU-limit claim.'},
    'field_presence':{'source_inventory_unchanged':True,'stdout_sha256':True,'stderr_sha256':True,
        'environment_snapshot':False,'no_original_missing_fields_backfilled':True},
    'earned_scope':['All42 selected cases reached PASS, including genuine synthetic selection-to-render paths and parent/recurrence boundary controls.',
        'Fixture uses synthetic analyzer evidence and controlled parent process/archive boundaries; do not label every case a full autonomous process/model run.'],
    'non_claims':['No fullCI/Repair job or merge acceptance.','No public2/3/20 full-run acceptance from these42 controls.',
        'No natural-music, beat/downbeat, vocal absence, intro artistry or general DJ quality qualification.',
        'No discovery-retention canonical installation or speed claim.','No scratch archival or deletion occurred as part of this check.'],
    'review_execution':{'stdlib_only':True,'target_imports':False,'numerical_reexecution':False,'media_reads':False,'cloud_actions':False}}
assert sources == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
assert tests == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
for path,s,raw in held:
    assert stamp(path) == s and path.read_bytes() == raw and stamp(path) == s
out = ROOT/'.runtime/tmp-volume-verification-independent/TECHNIQUE42-QUALIFIED.json'
raw = (json.dumps(report,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode()
with out.open('xb') as f:
    f.write(raw)
assert out.read_bytes() == raw
print(json.dumps(ref(out.relative_to(ROOT).as_posix(),raw)))
