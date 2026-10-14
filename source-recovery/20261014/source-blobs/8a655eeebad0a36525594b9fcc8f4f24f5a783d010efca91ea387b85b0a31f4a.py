"""Independent stdlib metadata review; no project imports or remote path restat."""
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET

ROOT = Path.cwd().resolve()
HERE = ROOT / '.runtime/artbeat-timing-runtime349-actual'
PREFIX = '/workspaces/djai-engine/'
retained = {}


def physical(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not path.is_symlink()
    assert path.resolve() == path
    parents = []
    for p in path.parents:
        a = p.lstat()
        assert stat.S_ISDIR(a.st_mode) and not p.is_symlink() and p.resolve() == p
        parents.append((str(p), a.st_dev, a.st_ino, a.st_mode))
    return ((s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
             s.st_mtime_ns, s.st_ctime_ns), tuple(parents))


def read(path):
    assert path.is_absolute()
    original = physical(path)
    assert original[0][4] <= 16 * 1024**2
    raw = path.read_bytes()
    assert physical(path) == original
    assert retained.setdefault(str(path), (raw, original)) == (raw, original)
    return raw


def decode(path):
    return json.loads(read(path), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def reference(path, spelling=None):
    raw = read(path)
    return dict(path=spelling or path.relative_to(ROOT).as_posix(), bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())


def cloud_reference(relative):
    p = ROOT / relative
    return reference(p, PREFIX + relative)


def map_rows(rows):
    out = {}
    for row in rows:
        assert set(row) == {'path', 'bytes', 'sha256'}
        assert isinstance(row['path'], str) and PurePosixPath(row['path']).is_absolute()
        assert '..' not in PurePosixPath(row['path']).parts and '\\' not in row['path']
        assert type(row['bytes']) is int and row['bytes'] >= 0
        assert re.fullmatch('[0-9a-f]{64}', row['sha256'])
        assert row['path'] not in out
        out[row['path']] = row
    return out


runtime_path = HERE / 'runtime.json'
runtime_ref = reference(runtime_path, PREFIX + '.runtime/cloud-reports/artbeat-timing-diagnostic-runtime-admission.json')
assert runtime_ref['bytes'] == 7850636
assert runtime_ref['sha256'] == '557f1438393e29cf2cc2d711f5d678de852d790e74644c35cb3c6880f5842831'
runtime = decode(runtime_path)
footer_path = HERE / 'ORIGINAL-TRANSPORT-FOOTER.txt'
footer = decode(footer_path)
assert footer['runtime_reference'] == runtime_ref
assert footer['metadata_only_artbeat_timing_runtime_composition_complete'] is True
assert (footer['files'], footer['distribution_count'], footer['fingerprint_states'],
        footer['original_rows_preserved'], footer['actual_control_cases'], footer['diagnostic_role_count']) == (20609, 45, 18, 20435, 8, 13)
assert type(footer['elapsed_seconds']) in (int, float) and math.isfinite(footer['elapsed_seconds'])
assert 0 <= footer['elapsed_seconds'] < 300
assert all(footer[k] is False for k in ('model_loaded', 'numeric_evaluation', 'target_imports'))

old_path = ROOT / '.runtime/cloud-reports/artbeat-eight-runtime-admission1.json'
old_ref = reference(old_path, PREFIX + '.runtime/cloud-reports/artbeat-eight-runtime-admission1.json')
assert (old_ref['bytes'], old_ref['sha256']) == (7807134, '086e4776d680dce0ec763de4543f24c36b46fa2652589881fe248ba774f96e67')
old = decode(old_path)
assert runtime['previous_artbeat_runtime_reference'] == old_ref
old_rows, fresh_rows = map_rows(old['files']), map_rows(runtime['files'])
assert len(old_rows) == 20435 and len(fresh_rows) == 20609
assert list(fresh_rows) == sorted(fresh_rows)
assert all(fresh_rows.get(path) == row for path, row in old_rows.items())
changed = [k for k in old if runtime[k] != old[k]]
assert set(changed) == {'schema', 'status', 'files'}
assert runtime['schema'] == 'artbeat-timing-diagnostic-runtime-admission-v1'
assert runtime['status'] == 'metadata_composed_after_actual_eight_timing_controls_not_corpus_diagnosis'
assert all(runtime[k] is False for k in ('model_loaded', 'numeric_evaluation', 'target_imports', 'madmom_models_included'))
assert len(runtime['distribution_closure']) == 45 and len(runtime['fingerprint_metadata']) == 18
assert len(runtime['original_forty_versions']) == 40
assert runtime['checkpoint_reference'] == old['checkpoint_reference']
assert runtime['model_manifest_reference'] == old['model_manifest_reference']

family = 'development/artbeat-timing-diagnostic-candidate/implementation/'
composer = 'development/artbeat-timing-runtime-composition-candidate/'
freeze_ref = cloud_reference(composer + 'SOURCE-FREEZE.json')
assert (freeze_ref['bytes'], freeze_ref['sha256']) == (62862, '60c142bfaac6a9b84e537c99d8a671ffc317ff0b7b49518f0721924082dec2bf')
freeze = decode(ROOT / (composer + 'SOURCE-FREEZE.json'))
assert freeze['owned_members'] + freeze['external_members'] == freeze['total_members'] == 349
assert runtime['diagnostic_composition_source_freeze_reference'] == freeze_ref
assert runtime['diagnostic_composition_source_reference'] == cloud_reference(composer + 'compose_runtime.py')
assert (runtime['diagnostic_composition_source_reference']['bytes'], runtime['diagnostic_composition_source_reference']['sha256']) == (22027, 'f717ba04efcac81413e26bc79f1eebeb784abede1d9be0570c6a529690fdc0a7')

checked = []
for row in freeze['files'] + freeze['external_files']:
    assert not PurePosixPath(row['path']).is_absolute() and '..' not in PurePosixPath(row['path']).parts
    assert reference(ROOT / row['path']) == {k: row[k] for k in ('path', 'bytes', 'sha256')}
    cloud = {k: row[k] for k in ('path', 'bytes', 'sha256')}
    cloud['path'] = PREFIX + cloud['path']
    assert fresh_rows[cloud['path']] == cloud
    checked.append(row['path'])
assert len(checked) == len(set(checked)) == 349
assert fresh_rows[freeze_ref['path']] == freeze_ref

diagnostic_ref = cloud_reference(family + 'SOURCE-SUCCESSOR-FREEZE.json')
assert (diagnostic_ref['bytes'], diagnostic_ref['sha256']) == (59920, '06d108f63ebcf1c30b7efb481c87cc7f2149881b78567caffdb55634a4358b1f')
assert runtime['diagnostic_source_freeze_reference'] == diagnostic_ref
diagnostic = decode(ROOT / (family + 'SOURCE-SUCCESSOR-FREEZE.json'))
for row in diagnostic['owned'] + diagnostic['external']:
    assert reference(ROOT / row['path']) == {k: row[k] for k in ('path', 'bytes', 'sha256')}
    assert fresh_rows[PREFIX + row['path']] == {**{k: row[k] for k in ('path', 'bytes', 'sha256')}, 'path': PREFIX + row['path']}

sources = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
assert sources == runtime['source_members'] == old['source_members'] and len(sources) == 114
assert tests == runtime['test_members'] == old['test_members'] and len(tests) == 125
roles = {'bootstrap':'run_diagnostic.py', 'component':'measure_diagnostic.py', 'core':'diagnostic_core.py',
         'assessment_core':'assessment_core.py', 'bar_audit':'bar_audit.py', 'authority':'authority.py',
         'helper':'original-measure_b03.py.txt', 'original_phase':'original-phase.py.txt',
         'original_bootstrap':'original-run_artbeat.py.txt', 'protocol_copy':'PROTOCOL.json',
         'admission_requirements':'ADMISSION-REQUIREMENTS.json'}
roles = {k:family+v for k,v in roles.items()}
roles.update(method='development/artbeat-timing-diagnostic-candidate/DIAGNOSTIC-PROTOCOL.json',
             method_proposal='development/artbeat-timing-diagnostic-candidate/SOURCE-PROPOSAL.json')
assert set(runtime['diagnostic_roles']) == set(roles)
for role, path in roles.items():
    assert runtime['diagnostic_roles'][role] == cloud_reference(path) == fresh_rows[PREFIX + path]
assert runtime['diagnostic_protocol_reference'] == runtime['diagnostic_roles']['method']

selection_rel = '.runtime/cloud-reports/artbeat-timing-runtime-composition-selection.json'
selection = decode(ROOT / selection_rel)
assert runtime['diagnostic_composition_inputs_reference'] == cloud_reference(selection_rel)
controls = runtime['actual_diagnostic_controls']
assert controls['status'] == 'eight_actual_timing_software_controls_reproved'
assert controls['musical_or_provider_qualification'] is False
assert controls['records'] == selection['records']
assert controls['qualification_reference'] == selection['qualification_reference']
qpath = ROOT / '.runtime/artbeat-timing333-controls-actual/QUALIFIED.json'
q = decode(qpath)
assert reference(qpath, selection['qualification_reference']['path']) == selection['qualification_reference']
assert q['schema'] == 'artbeat-timing-diagnostic-eight-controls-actual-qualification-v1'
assert q['status'] == 'qualified_actual_eight_software_controls'
assert q['outcomes'] == dict(passed=8, failed=0, errors=0, skipped=0)
assert q['original_cloud_records'] == {k + '_reference': v for k,v in controls['records'].items()}
manifest = decode(ROOT / (family + 'CONTROL-MANIFEST.json'))
assert controls['case_ids'] == manifest['case_ids'] and len(set(controls['case_ids'])) == 8
assert q['exact_cases'] == manifest['junit_identities']

packet = ROOT / '.runtime/artbeat-timing333-controls-actual'
actual_paths = {'guard': packet/'guarded-6169a03f175049fcb3363028df2bffa2/result.json',
                'stdout': packet/'guarded-6169a03f175049fcb3363028df2bffa2/stdout.txt',
                'stderr': packet/'guarded-6169a03f175049fcb3363028df2bffa2/stderr.txt', 'junit':packet/'tests.xml'}
for role, path in actual_paths.items():
    row = controls['records'][role]
    assert reference(path, row['path']) == row == fresh_rows[row['path']]
g = decode(actual_paths['guard'])
assert g['status'] == 'complete' and g['returncode'] == 0 and g['source_inventory_unchanged'] is True
assert g['limits'] == manifest['limits'] == q['limits']
assert g['command'] == q['exact_child_argv'] == manifest['argv'][manifest['argv'].index('--')+1:]
assert g['source_hashes_at_launch'] == {PREFIX+n: fresh_rows[PREFIX+n]['sha256'] for n in sources}
assert g['stdout_sha256'] == controls['records']['stdout']['sha256'] and g['stderr_sha256'] == controls['records']['stderr']['sha256']
x = ET.fromstring(read(actual_paths['junit']))
assert [dict(classname=c.get('classname'),name=c.get('name')) for c in x.iter('testcase')] == manifest['junit_identities']
assert not any(list(c) for c in x.iter('testcase'))
for label in ('preflight', 'postflight'):
    p = ROOT / ('.runtime/timing-runtime349-cloud-' + label + '.txt')
    v = decode(p)
    assert v['freeze'] == composer + 'SOURCE-FREEZE.json' and v['checked'] == 349 and v['errors'] == []

for path, (body, original) in list(retained.items()):
    p = Path(path)
    assert physical(p) == original and p.read_bytes() == body and physical(p) == original
record = {'schema':'artbeat-timing-runtime349-independent-metadata-review-v1',
          'status':'qualified_metadata_composition_original_transport_scope', 'runtime_reference':runtime_ref,
          'original_runtime_reference':old_ref, 'original_transport_footer_reference':reference(footer_path),
          'original_tool_exit':'root-observed PTY53594 exit0; not a separately captured process receipt',
          'original_transport_elapsed_seconds':footer['elapsed_seconds'],
          'original_runtime_rows':20435, 'composed_runtime_rows':20609, 'added_rows':174,
          'unchanged_original_keys_except_schema_status_files':True,
          'distribution_count':45,'fingerprint_states':18,'original_forty_versions':40,
          'production_members':sources,'permanent_test_members':tests,
          'composition_source_freeze':freeze_ref,'diagnostic_source_freeze':diagnostic_ref,
          'diagnostic_roles':runtime['diagnostic_roles'], 'actual_diagnostic_controls':controls,
          'source349_current_full_bytes_match':True,'original_source_roles_model_native_closure_preserved':True,
          'limitations':['No separately captured composer stdout/stderr digests; footer is original combined SSH tool output.',
                         'Linux physical and full runtime proof declarations retained from original cloud execution; no Windows restat of those paths.',
                         'Only software8 and metadata composition qualified; diagnostic corpus execution and musical/provider conclusions remain unearned.',
                         'No media, CSV, logits bodies or checkpoint opened; no target imports, tests, cloud jobs, network or Git mutations.'],
          'retained_local_metadata':[reference(Path(p)) for p in retained]}
raw = (json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
out = HERE/'QUALIFIED-INDEPENDENT.json'
with out.open('xb') as f:
    f.write(raw)
assert out.read_bytes() == raw
print(json.dumps({'path':out.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
                  'status':record['status']}))
