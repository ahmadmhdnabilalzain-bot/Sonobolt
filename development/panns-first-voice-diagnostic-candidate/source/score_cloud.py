"""Bounded acoustic-only Cnn6 inference: opaque source windows, no GT or ASR."""
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np
import soundfile as sf
import torch
import torchaudio

ROOT = Path('/tmp/djai-panns-first-voice-diagnostic-20261014')
REPO = Path('/tmp/djai-manual-cue-dev-run-20261014/repository')
COMMIT = '40f9399db8844d3a1d04e94c8c5c821d0df8d49e'
TARGET = ('Singing', 'Rapping', 'Humming', 'Choir', 'Speech', 'Music')

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

assert not (ROOT / 'RAW-SCORES.json').exists()
freeze_path = ROOT / 'PROTOCOL-FREEZE.json'; frozen_raw = freeze_path.read_bytes(); freeze = json.loads(frozen_raw)
assert freeze['status'] == 'frozen_before_panns_inference' and freeze['human_ground_truth_read'] is False
assert freeze['predictions_seen'] is False and freeze['professional_qualified'] is False
assert freeze['repository_commit'] == COMMIT
assert subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], text=True).strip() == COMMIT
for name, expected in freeze['source_files_sha256'].items():
    assert sha(REPO / name) == expected
for path, expected in freeze['input_file_sha256'].items():
    assert sha(Path(path)) == expected
request_path = ROOT / 'BLIND-REQUEST.json'; assert sha(request_path) == freeze['request_sha256']
request = json.loads(request_path.read_bytes()); assert set(request) == {'segments'} and len(request['segments']) == 14
import djai.tag_model as tag_model
assert Path(tag_model.__file__).resolve() == REPO / 'src/djai/tag_model.py'
tag_model.MODEL_ROOT = Path(freeze['model_root'])
for name, expected in freeze['model_inventory_sha256'].items():
    assert sha(tag_model.MODEL_ROOT / name) == expected
assert tag_model.installed_tag_model() is not None
predictor = tag_model.Cnn6Inference()
labels = [row['display_name'] for row in predictor.labels]
assert len(labels) == 527 and len(set(labels)) == 527 and all(name in labels for name in TARGET)
torch.set_num_threads(2); scored = []
for segment in request['segments']:
    assert set(segment) == {'id', 'path', 'source_sha256', 'start_frame', 'end_frame', 'sample_rate_hz', 'channels', 'native_pcm_sha256'}
    path = Path(segment['path']); assert sha(path) == segment['source_sha256']
    first, last = segment['start_frame'], segment['end_frame']
    assert type(first) is int and type(last) is int and 0 <= first < last
    with sf.SoundFile(path) as reader:
        assert reader.channels == segment['channels'] == 2 and reader.samplerate == segment['sample_rate_hz'] == 44100
        assert last <= len(reader) and .25 <= (last - first) / reader.samplerate <= 10
        reader.seek(first); native = reader.read(last - first, dtype='float32', always_2d=True)
    identity = hashlib.sha256(np.ascontiguousarray(native).tobytes()).hexdigest()
    assert identity == segment['native_pcm_sha256'] and np.isfinite(native).all()
    mono = native.mean(axis=1, dtype=np.float32)
    resampled = torchaudio.functional.resample(torch.from_numpy(mono), 44100, 32000).numpy()
    output = predictor(resampled)
    assert output.shape == (527,) and np.isfinite(output).all() and np.all((output >= 0) & (output <= 1))
    best = np.argsort(output)[::-1][:15]
    scored.append({'id': segment['id'], 'source_sha256': segment['source_sha256'], 'source_start_frame': first, 'source_end_frame': last,
                   'native_pcm_sha256': identity, 'native_sample_rate_hz': 44100, 'native_channels': 2,
                   'model_input_sample_rate_hz': 32000, 'model_input_frames': len(resampled),
                   'model_input_pcm_sha256': hashlib.sha256(np.ascontiguousarray(resampled).tobytes()).hexdigest(),
                   'target_class_raw_scores': {name: float(output[labels.index(name)]) for name in TARGET},
                   'top_classes': [{'label': labels[int(index)], 'raw_score': float(output[index])} for index in best],
                   'all_class_raw_scores': {name: float(value) for name, value in zip(labels, output)}})
for name, expected in freeze['model_inventory_sha256'].items():
    assert sha(tag_model.MODEL_ROOT / name) == expected
for name, expected in freeze['source_files_sha256'].items():
    assert sha(REPO / name) == expected
for path, expected in freeze['input_file_sha256'].items():
    assert sha(Path(path)) == expected
assert freeze_path.read_bytes() == frozen_raw and sha(request_path) == freeze['request_sha256']
report = {'status': 'diagnostic_acoustic_scores_only', 'segments': scored,
          'protocol_sha256': sha(freeze_path), 'request_sha256': sha(request_path), 'model_inventory_sha256': freeze['model_inventory_sha256'],
          'source_commit': COMMIT, 'tag_model_implementation_sha256': sha(Path(tag_model.__file__)),
          'diagnostic_implementation_sha256': sha(Path(__file__)), 'human_annotations_read': False,
          'class_names_are_model_vocabulary_not_human_labels': True, 'decision_authority': False,
          'professional_qualified': False, 'automatic_cue_acceptance_change': False,
          'preprocessing': freeze['preprocessing'], 'limits': ['Raw AudioSet clip-level sigmoid outputs are not calibrated probabilities or timing truth.',
              'No word, phrase, lead-vocal or lyric recognition is performed.', 'Two development songs cannot establish sensitivity or false-positive rates.',
              'Separated vocals share separator artifacts; they are a second view, not ground truth.', 'Public checkpoint training overlap with these sources is unverified.']}
with (ROOT / 'RAW-SCORES.json').open('x') as stream:
    json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False); stream.write('\n')
print(json.dumps({'status': report['status'], 'segments': len(scored), 'score_sha256': sha(ROOT / 'RAW-SCORES.json'),
                  'professional_qualified': False}))
