"""Compose metadata-only B03 admission from original cloud observations.

This script runs with the standard library on the local checkout. It does not
import a project/package, decode audio, verify remote file existence, or launch
the measurement. The driver must still prove every admitted cloud file before
imports, and the owner must supply an original-start typed launch grant.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'src/djai/__init__.py').is_file())
HERE = Path(__file__).resolve().parent
CLOUD = PurePosixPath('/workspaces/djai-engine')
INPUTS = {
    'distribution': ('.runtime/cloud-reports/intro-runtime-distribution-observation.json',
        12563501, 'fa6798bdf0de9e02de15cb15429487799391f242c265576fe758dea1afe33f39'),
    'imports': ('.runtime/cloud-reports/intro-runtime-import-observation.json',
        53294, '9c0c306cac171a5f0cbf9d765a1f8055d21920e492ef19d72356fe76f0b5c68b'),
    'inference': ('.runtime/cloud-reports/installed-beat-observation-durable-summary.json',
        133316, '09901edec849ca17e3c392eec0f277a65228f1010845b7c4cb6228c39ef99dde'),
    'guard': ('.runtime/cloud-reports/installed-beat-observation-durable-result.json',
        15109, 'b73df2da5f769660fc62a0ac34a186d35ace84d8218fa72da7c8ff982c99c2e1'),
    'current_source': ('.runtime/cloud-reports/paired-word-integrated-cloud-pins.json',
        203609, '7f4f0f3d7ec07a56e1fcc786bb4b2ca2ffc52d27873cc61c57eb6d372bb345f1'),
}
DRIVER_PIN = (22832, 'd1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
PROTOCOL_PIN = (3160, 'dbe5bbc3b379760a7e6f0a09c0504dd2b6938fce018f0f3229450ac3d4709670')


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode('utf-8')


def local_reference(path, expected=None):
    raw = path.read_bytes()
    identity = (len(raw), hashlib.sha256(raw).hexdigest())
    if expected is not None and identity != expected:
        raise ValueError('Original metadata/source identity differs: '+str(path))
    return {'path': str(CLOUD/path.relative_to(ROOT).as_posix()),
            'bytes': identity[0], 'sha256': identity[1]}, raw


def compose():
    records = {}; references = {}; files = {}
    for key, (name, count, sha) in INPUTS.items():
        reference, raw = local_reference(ROOT/name, (count, sha))
        records[key] = json.loads(raw); references[key] = reference

    def put(row):
        value = {key: row[key] for key in ('path', 'bytes', 'sha256')}
        if not PurePosixPath(value['path']).is_absolute():
            raise ValueError('Original cloud absolute path required.')
        previous = files.setdefault(value['path'], value)
        if previous != value:
            raise ValueError('Conflicting original file association: '+value['path'])

    distribution, imports, inference = (records[k] for k in
                                        ('distribution', 'imports', 'inference'))
    if (len(distribution['distribution_closure']) != 40
            or len(distribution['files']) != 19488
            or len(distribution['fingerprint_metadata']) != 18
            or imports['status'] != 'actual_imports_complete_no_inference'
            or len(inference['post_inference_mapped_files']) != 405
            or len(inference['new_native_files_not_pre_admitted']) != 10):
        raise ValueError('Original selected observation scope differs.')
    guard = records['guard']
    if (guard['status'] != 'complete' or guard['returncode'] != 0
            or guard['source_inventory_unchanged'] is not True
            or not guard['output_directory'].endswith('guarded-e3ca1a6ac65b4ecaaed38dd481b3bd05')):
        raise ValueError('Original carrier observation did not complete.')
    for stream in ('stdout', 'stderr'):
        ref, raw = local_reference(ROOT/('.runtime/cloud-reports/installed-beat-observation-durable-'+stream+'.txt'))
        if ref['sha256'] != guard[stream+'_sha256']:
            raise ValueError('Original carrier stream association differs.')
        put(ref)
        if stream == 'stdout':
            final = json.loads(raw.decode('utf-8').splitlines()[-1])
            original_summary = {'path': '/workspaces/djai-engine/.runtime/installed-beat-observation/observation-65737df271aa46a18763f0a65b0f6b70/summary.json',
                'bytes': references['inference']['bytes'], 'sha256': references['inference']['sha256']}
            if final != {'summary_reference': original_summary, 'terminal_observation_complete': True}:
                raise ValueError('Original carrier terminal footer differs.')
            put(original_summary)
    for row in distribution['files']+imports['mapped_files']:
        put(row)
    for row in inference['post_inference_mapped_files']:
        put(row['reference'])
    for ref in references.values():
        put(ref)
    current = records['current_source']['files']
    members = sorted(n for n in current if n.startswith('src/djai/') and n.endswith('.py'))
    actual_members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    if members != actual_members or len(members) != 114:
        raise ValueError('Current production source membership differs.')
    for name in members+['scripts/run_guarded_check.py']:
        row, _ = local_reference(ROOT/name, (current[name]['bytes'], current[name]['sha256']))
        put(row)
    for name, pin in [('measure_b03.py', DRIVER_PIN), ('B03-PROTOCOL.json', PROTOCOL_PIN),
                      ('guard_b03.py', (5982, '4d88519bd96816fb5f095eb94f8f3f4330903930ff9352be0115d16de2370eb4')),
                      ('run_b03.py', None)]:
        row, raw = local_reference(HERE/name, pin); put(row)
        if name == 'B03-PROTOCOL.json':
            protocol = json.loads(raw)
    manifest, _ = local_reference(ROOT/protocol['manifest_relative_path'],
        (protocol['manifest_bytes'], protocol['manifest_sha256']))
    put(manifest)
    # JAMS are hashed only; their contents are never parsed by this composer.
    for case in protocol['cases']:
        annotation, _ = local_reference(ROOT/case['annotation_relative_path'],
            (case['annotation_bytes'], case['annotation_sha256']))
        put(annotation)
        # Existing corpus media are not opened here. Actual cloud admission is
        # mandatory before the measurement's first decoder/model call.
        put({'path': str(CLOUD/case['audio_relative_path']),
             'bytes': case['audio_bytes'], 'sha256': case['audio_sha256']})
    roots = {name: imports['origins'][name] for name in ('djai','beat_this','torch','torchaudio','soxr')}
    roots['psutil'] = '/workspaces/djai-engine/.venv/lib/python3.11/site-packages/psutil/__init__.py'
    if any(path not in files for path in roots.values()):
        raise ValueError('Pre-import selected origin omitted from full file closure.')
    for name in ('models/beat-this-small0/manifest.json','models/beat-this-small0/small0.ckpt'):
        if str(CLOUD/name) not in files:
            raise ValueError('Original installed BeatThis model missing from admission.')
    return {'schema': 'intro-rhythm-runtime-admission-v1',
        'status': 'metadata_composed_pending_original_cloud_file_and_live_launch_admission',
        'files': [files[name] for name in sorted(files)], 'source_members': members,
        'import_roots': roots, 'distribution_observation_reference': references['distribution'],
        'import_observation_reference': references['imports'],
        'inference_mapping_observation_reference': references['inference'],
        'original_inference_summary_reference': original_summary,
        'original_inference_guard_reference': references['guard'],
        'current_source_observation_reference': references['current_source'],
        'distribution_closure': distribution['distribution_closure'],
        'fingerprint_metadata': distribution['fingerprint_metadata'],
        'unresolved_optional_linkage': distribution['unresolved_ldd_rows'],
        'scope': 'Finite two existing GuitarSet sources, original current114, full40 RECORD observations/18 METADATA states plus all405 actual mappings. No corpus audio was opened locally; no model, musical qualification, new deadline or launch executed.'}


if __name__ == '__main__':
    value = compose()
    destination = HERE/'B03-RUNTIME-REVIEWED-COMPOSED.json'
    raw = encoded(value)
    if len(raw) > 16*1024**2:
        raise ValueError('Runtime exceeds original16MiB metadata budget.')
    with destination.open('xb') as handle:
        handle.write(raw)
    print(json.dumps({'path': str(CLOUD/destination.relative_to(ROOT).as_posix()),
        'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
        'members': len(value['files']), 'status': value['status']}))
