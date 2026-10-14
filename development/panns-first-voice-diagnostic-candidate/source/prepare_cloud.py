"""Freeze development-only acoustic windows before PANNs inference; no GT."""
import hashlib
import json
from pathlib import Path
import subprocess
import soundfile as sf
import numpy as np

ROOT = Path('/tmp/djai-panns-first-voice-diagnostic-20261014')
BASE = Path('/tmp/djai-manual-cue-dev-run-20261014')
REPO = BASE / 'repository'
MODEL = Path('/workspaces/djai-engine/models/panns-cnn6')
COMMIT = '40f9399db8844d3a1d04e94c8c5c821d0df8d49e'
CASES = (
    ('rxbyn-bad-side', '24090af9ca4886bb0551f7c1896c249af3311cce1c585092054ed5c428834d44', '37d7633f79844ac8818464ae03199eb1', 'bc45ae4e4b6543c1b252f3c25828e11b', '2d58146eccfee9f091a096c57da5454d3d79da754471dd8aa9aed98c500262c5'),
    ('le-mus-e-d-air-contemporain-kptn', 'b1ae1344f2175ae6ac557b12e13fa0588a2f0b8e306d44c33817a0cad074c9fd', '5ed5350c8e744c9c9695feacbec18798', 'c2346607182a475d922076b12c84f1dd', 'efca17bb1e889bf1c729f47a351a01155fc8d76eb7561d9dc2e93f81ed8101ae'),
)

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False); stream.write('\n')

assert ROOT.is_dir() and not (ROOT / 'PROTOCOL-FREEZE.json').exists()
assert subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], text=True).strip() == COMMIT
freeze_path = BASE / 'BLIND-INPUT-FREEZE.json'; blind = json.loads(freeze_path.read_bytes())
inputs = {str(freeze_path): sha(freeze_path)}
source_inventory = {}
for name in subprocess.check_output(['git', '-C', str(REPO), 'ls-tree', '-r', '--name-only', COMMIT, '--', 'src/djai'], text=True).splitlines():
    path = REPO / name
    assert path.read_bytes() == subprocess.check_output(['git', '-C', str(REPO), 'show', COMMIT + ':' + name])
    source_inventory[name] = sha(path)
assert len(source_inventory) == 121
import djai.tag_model as tag_model
assert Path(tag_model.__file__).resolve() == REPO / 'src/djai/tag_model.py'
tag_model.MODEL_ROOT = MODEL  # Explicit existing asset location; no source mutation or install.
manifest = tag_model.installed_tag_model(); assert manifest is not None
model_inventory = {name: sha(MODEL / name) for name in ('manifest.json', 'checkpoint.pth', 'labels.csv', 'ontology.json')}
assert set(path.name for path in MODEL.iterdir()) == set(model_inventory)
assert model_inventory['checkpoint.pth'] == '8a17541944f2623a2a0164e072ac2f915dcedca99968083cc44bfbc7eb682275'
with (MODEL / 'checkpoint.pth').open('rb') as stream:
    assert hashlib.file_digest(stream, 'md5').hexdigest() == manifest['checkpoint_publisher_md5'] == 'e25e26b84585b14c7754c91e48efc9be'
rows = []; associations = []
for case, source_sha, separation_job, voice_job, evidence_sha in CASES:
    catalog = next(row for row in blind['tracks'] if row['case_id'] == case)
    assert catalog['split_proposal'] == 'development' and catalog['source_sha256'] == source_sha
    source = BASE / case / 'source.mp3'; assert sha(source) == source_sha
    analysis = BASE / case / 'output/analysis'
    separation_path = analysis / ('job-' + separation_job) / 'separation.json'
    separation = json.loads(separation_path.read_bytes())
    assert separation['status'] == 'complete' and separation['source_sha256'] == source_sha
    canonical = Path(separation['canonical_path']); assert sha(canonical) == separation['canonical_sha256']
    vocals_row = next(row for row in separation['stems'] if row['name'] == 'vocals')
    vocals = Path(vocals_row['path']); assert sha(vocals) == vocals_row['sha256']
    evidence_path = analysis / ('job-' + voice_job) / 'intro.json'; assert sha(evidence_path) == evidence_sha
    evidence = json.loads(evidence_path.read_bytes())
    assert evidence['source_sha256'] == source_sha and evidence['canonical_sha256'] == sha(canonical)
    assert evidence['vocals_sha256'] == sha(vocals) and evidence['time_origin_seconds'] == 0
    for receipt in evidence['reports'].values():
        path = Path(receipt['path']); assert sha(path) == receipt['sha256']; inputs[str(path)] = sha(path)
    for path in (source, canonical, vocals, separation_path, evidence_path):
        inputs[str(path)] = sha(path)
    original_files = {str(path): sha(path) for path in (BASE / case / 'output').rglob('*') if path.is_file()}
    inputs.update(original_files)
    rate = evidence['sample_rate_hz']; assert rate == 44100
    first = evidence['intervals'][0]
    words = evidence['transcription']['lexical_projection']['words']
    later = next(word for word in words if word['start_frame'] >= first['end_frame'])
    ten = 10 * rate; five = 5 * rate
    windows = [('before_first_svd', max(0, first['start_frame'] - ten), first['start_frame']),
               ('straddling_first_svd', max(0, first['start_frame'] - five), max(0, first['start_frame'] - five) + ten),
               ('later_asr_phrase', max(0, later['start_frame'] - 2 * rate), max(0, later['start_frame'] - 2 * rate) + ten)]
    if first['start_frame'] < ten:
        windows.append(('fixed_opening_with_declared_svd_overlap', 0, ten))
    case_id = hashlib.sha256(('panns-dev-source|' + source_sha).encode()).hexdigest()[:20]
    for role, start, end in windows:
        assert 0 <= start < end and end - start <= ten
        for view, path in (('original', source), ('separated_vocals', vocals)):
            with sf.SoundFile(path) as reader:
                assert reader.samplerate == rate and reader.channels == 2 and end <= len(reader)
                reader.seek(start); pcm = reader.read(end - start, dtype='float32', always_2d=True)
            assert pcm.shape == (end - start, 2) and np.isfinite(pcm).all()
            identifier = hashlib.sha256((case_id + '|' + role + '|' + view).encode()).hexdigest()[:24]
            rows.append({'id': identifier, 'path': str(path), 'source_sha256': sha(path), 'start_frame': start, 'end_frame': end,
                         'sample_rate_hz': rate, 'channels': 2,
                         'native_pcm_sha256': hashlib.sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()})
            associations.append({'id': identifier, 'case_id': case_id, 'view': view, 'role': role,
                                 'start_seconds': start / rate, 'end_seconds': end / rate,
                                 'svd_overlap_seconds': max(0, min(end, first['end_frame']) - max(start, first['start_frame'])) / rate,
                                 'short_unpadded_pre_interval': end - start < ten})
assert len(rows) == 14 and len({row['id'] for row in rows}) == 14
assert all(sha(Path(path)) == expected for path, expected in inputs.items())
assert model_inventory == {name: sha(MODEL / name) for name in model_inventory}
save(ROOT / 'BLIND-REQUEST.json', {'segments': rows})
save(ROOT / 'ASSOCIATIONS.json', {'segments': associations, 'no_human_annotations_read': True,
    'window_selection_basis': 'Existing source-SVD first interval and first retained ASR word after its end, frozen before PANNs predictions.'})
save(ROOT / 'PROTOCOL-FREEZE.json', {'status': 'frozen_before_panns_inference', 'request_sha256': sha(ROOT / 'BLIND-REQUEST.json'),
    'association_sha256': sha(ROOT / 'ASSOCIATIONS.json'), 'repository_commit': COMMIT, 'source_files_sha256': source_inventory,
    'model_root': str(MODEL), 'model_inventory_sha256': model_inventory, 'input_file_sha256': inputs,
    'development_cases': 2, 'segments': 14, 'target_class_names': ['Singing', 'Rapping', 'Humming', 'Choir', 'Speech', 'Music'],
    'preprocessing': 'Native FLOAT32 stereo window arithmetic mono mean, torchaudio resample to 32000 Hz; no normalization or padding.',
    'special_geometry': 'Rxbyn has only8.214 seconds before first source-SVD interval: keep unpadded shorter control and separately label ten-second opening overlap.',
    'human_ground_truth_read': False, 'predictions_seen': False, 'decision_authority': False, 'professional_qualified': False,
    'implementation_sha256': sha(Path(__file__))})
print(json.dumps({'status': 'frozen_before_panns_inference', 'segments': 14, 'protocol_sha256': sha(ROOT / 'PROTOCOL-FREEZE.json'),
                  'windows': associations, 'professional_qualified': False}, indent=2))
