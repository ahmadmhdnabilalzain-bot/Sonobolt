"""Freeze executable sources and existing assets without loading models/audio."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
REPO = Path('/tmp/djai-manual-cue-dev-run-20261014/repository')
COMMIT = '40f9399db8844d3a1d04e94c8c5c821d0df8d49e'
def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

assert not (ROOT / 'SOURCE-FREEZE-V4.json').exists()
assert sha(ROOT/'SOURCE-FREEZE.json') == '2166b9e96e209bafe11023cf8dfe603d2ad3a8cdd240d6cd092b229574c5eea6'
assert sha(ROOT/'SOURCE-FREEZE-V3.json') == '382ae6d59d9e7297a8fd7ddafe5ef636794c11f6d8d302606bc2804448c9b841'
runner=json.loads((ROOT/'PROTOCOL-RUNNER-V4.json').read_bytes())
assert runner['predictions_seen'] is False and runner['decision_thresholds_changed'] is False
assert subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], text=True).strip() == COMMIT
source = {}
for name in subprocess.check_output(['git', '-C', str(REPO), 'ls-tree', '-r', '--name-only', COMMIT, '--', 'src/djai'], text=True).splitlines():
    path = REPO / name
    assert path.read_bytes() == subprocess.check_output(['git', '-C', str(REPO), 'show', COMMIT + ':' + name])
    source[name] = sha(path)
assert len(source) == 121
from djai.intro_worker import installed_vocal_entry_models
from djai import tag_model, veracity_model, turbo_int8_model, stem_model
voice, words, _, _, backend = installed_vocal_entry_models(); assert backend == 'turbo-int8'
tag = tag_model.installed_tag_model(); stem = stem_model.installed_stem_model(); assert tag and stem
assets = {}
for model_root, names in (
    (tag_model.MODEL_ROOT, ['manifest.json', *tag['assets']]),
    (stem_model.MODEL_ROOT, ['manifest.json', 'checkpoint.pt']),
    (turbo_int8_model.MODEL_ROOT, ['manifest.json', *turbo_int8_model.ASSETS]),
    (veracity_model.MODEL_ROOT, ['acquisition-manifest.json', *voice['assets']])):
    for name in names:
        path = (model_root / name).resolve(strict=True); assets[str(path)] = sha(path)
source_names = ['policy.py', 'common.py', 'run_case_cloud.py', 'run_batch_cloud.py', 'freeze_runtime_cloud.py',
                'freeze_protocol_cloud.py', 'freeze_admission_cloud.py', 'freeze_policy_v2_cloud.py', 'test_policy.py', 'evaluate_cloud.py',
                'native_view.py', 'test_native_view.py', 'freeze_runner_v4_cloud.py']
assert all((ROOT / name).is_file() for name in source_names)
result = {'status': 'runtime_frozen_requires_exact_publication_authorization', 'engine_commit': COMMIT,
          'runner_v4_sha256':sha(ROOT/'PROTOCOL-RUNNER-V4.json'),
          'predecessor_runtime_freeze_sha256':sha(ROOT/'SOURCE-FREEZE-V3.json'),
          'engine_source_sha256': source, 'experiment_source_sha256': {name: sha(ROOT / name) for name in source_names},
          'installed_model_file_sha256': assets, 'model_manifests': {'svd': voice, 'asr': words, 'panns': tag, 'separation': stem[1]},
          'dependency_versions': {name: importlib.metadata.version(name) for name in
              ('numpy', 'soundfile', 'torch', 'torchaudio', 'faster-whisper', 'ctranslate2')},
          'ground_truth_read': False, 'audio_read': False, 'predictions_seen': False, 'professional_qualified': False}
with (ROOT / 'SOURCE-FREEZE-V4.json').open('x') as stream:
    json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False); stream.write('\n')
print(json.dumps({'status': result['status'], 'source_freeze_sha256': sha(ROOT / 'SOURCE-FREEZE-V4.json'),
    'source_files': len(source), 'experiment_files': len(source_names), 'model_assets': len(assets), 'professional_qualified': False}))
