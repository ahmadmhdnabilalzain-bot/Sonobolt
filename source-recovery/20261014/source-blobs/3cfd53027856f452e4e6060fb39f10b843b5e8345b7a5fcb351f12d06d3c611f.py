"""Export and verify the final same-song kick-groove remake."""
import json
import os
from pathlib import Path
import shutil
import sys
import time
import zipfile
import numpy as np
import soundfile as sf

root = Path('/tmp/djai-three-song-rightnow-v3-20261013')
deadline = time.monotonic() + 570
if any(os.environ.get(k) != '2' for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')):
    raise ValueError('Existing CPU2 resource guard required.')
for key in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_DATASETS_OFFLINE'):
    os.environ[key] = '1'
sys.path[:0] = [str(Path(__file__).resolve().parent), str(root / 'src'), str(root / 'operator')]
from export_guard import admit_output
from export_v3 import restore_proofs
from export_listening_mp3 import file_reference, observe, probe, owned_json, remaining
from djai.prepared_set import intro_contract as C
from djai.jobs import run_worker

folder = root / 'remake-v4-final'
result_path = folder / 'RESULT.json'
result_reference = file_reference(result_path, deadline)
result = json.loads(result_path.read_text())
assert result['status'] == 'complete' and result['schema'] == 'experimental-djai-source-kick-groove-v4'
held = restore_proofs(C, result['retained_dependencies'])
assert result['synthetic_kick_samples'] == 0 and result['quarter_note_kick_fill'] is False
destination = folder / 'delivery-ready'
destination.mkdir(exist_ok=False)
intro = result['audio'][1]
vocal = run_worker(Path(intro['path']), folder / 'qa-jobs', module='djai.vocal_worker',
                   result_name='sound-evidence.json', parameters={'model': 'cnn6', 'window_seconds': 2},
                   timeout_seconds=remaining(deadline), memory_mib=3072)
assert vocal['status'] == 'complete' and vocal['source_sha256'] == intro['sha256']
base = sf.read(result['audio'][3]['path'], dtype='float32', always_2d=True)[0]
prepared = sf.read(intro['path'], dtype='float32', always_2d=True)[0]
half = len(base) // 2
cue_start = round(result['cue_start_seconds'] * 44100)
assert np.array_equal(base[:half], base[half:]) and np.array_equal(base[:cue_start], prepared[:cue_start])
donor = result['source_kick_extraction']['components'][1]
source_phrase = sf.read(donor['path'], dtype='float32', always_2d=True)[0]
saved_kick = sf.read(result['audio'][4]['path'], dtype='float32', always_2d=True)[0]
expected = source_phrase.astype('float64') * result['global_constant_attenuation']
error = float(np.max(np.abs(saved_kick[:half] - expected.astype('float32'))))
assert error == 0 and np.array_equal(saved_kick[:half], saved_kick[half:])
exports = []
for reference in result['audio']:
    source = Path(reference['path'])
    admit_output(file_reference, reference, result['retained_dependencies'], deadline)
    wav = destination / source.name
    with source.open('rb') as a, wav.open('xb') as b:
        shutil.copyfileobj(a, b, 1024 * 1024)
    mp3 = wav.with_suffix('.mp3')
    command = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file,pipe',
               '-i', str(wav), '-map', '0:a:0', '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '320k', str(mp3)]
    code, out, stderr = observe(command, deadline, destination, source.stem + '-encode')
    assert code == 0 and stderr.stat().st_size == 0
    command = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe',
               '-i', str(mp3), '-f', 'null', '-']
    decoded, out, decode_stderr = observe(command, deadline, destination, source.stem + '-decode')
    assert decoded == 0 and decode_stderr.stat().st_size == 0
    metadata, seconds, probe_receipt = probe(mp3, deadline, destination, source.stem + '-probe')
    exports.append({'wav': file_reference(wav, deadline), 'mp3': file_reference(mp3, deadline), 'frames': reference['frames'],
                    'wav_duration_seconds': reference['frames'] / 44100, 'encoder_returncode': code, 'decoder_returncode': decoded,
                    'encode_stderr_bytes': 0, 'decode_stderr_bytes': 0, 'probe_receipt': probe_receipt})
previous = root / 'remake-v3/delivery/Right Now (Na Na Na) - Opening Preview v3.mp3'
old_reference = file_reference(previous, deadline)
assert old_reference['sha256'] == '64db1dcf0f2775fdfb8eae4c2c94d8f965ddb1ab7ca48b0dccc70867a6cdf2af'
comparison = destination / 'Right Now (Na Na Na) - Previous v3 Opening.mp3'
with previous.open('rb') as a, comparison.open('xb') as b:
    shutil.copyfileobj(a, b)
decoded, out, err = observe(['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-i', str(comparison), '-f', 'null', '-'],
                             deadline, destination, 'previous-v3-decode')
assert decoded == 0 and err.stat().st_size == 0
source_examples = []
for ref in result['source_kick_extraction']['components'][1:]:
    source = Path(ref['path'])
    assert file_reference(source, deadline)['sha256'] == ref['sha256']
    target = destination / ('Source - ' + source.name)
    with source.open('rb') as a, target.open('xb') as b:
        shutil.copyfileobj(a, b)
    source_examples.append(file_reference(target, deadline))
receipt = {'status': 'complete_experimental_remake_exports', 'schema': 'djai.source-kick-groove-delivery-v4',
           'result_reference': result_reference, 'exports': exports, 'previous_opening_comparison': file_reference(comparison, deadline),
           'source_examples': source_examples, 'intro_frames': result['intro_frames'], 'cue_start_seconds': result['cue_start_seconds'],
           'global_constant_attenuation': result['global_constant_attenuation'], 'original_ingress_frame': result['original_ingress_frame'],
           'selected_four_bar_source': result['selected_four_bar_source'], 'native_drums_preserved_on_original_clock': True,
           'synthetic_kick_samples': 0, 'quarter_note_kick_fill': False, 'true_peak_published': result['true_peak_published'],
           'structural_summary': {'base_halves_sample_identical': True, 'cue_only_in_final_bar': True,
                                  'kick_halves_sample_identical': True, 'source_kick_donor_pcm_maximum_error': error},
           'kick_support_intervals': result['kick_donor_intervals'], 'native_attack_suppressions': result['native_attack_suppressions'],
           'collision_suppression_fade_frames': result['collision_suppression_fade_frames'],
           'qa': {'worker': vocal, 'maximum_vocal_score': max(r['vocal_score'] for r in vocal['analysis']['intervals']),
                  'residual_voice_status': 'unknown', 'intro_asr': 'not run'},
           'limitations': result['limitations'], 'production_ready': False}
C._verify(held)
file_reference(result_path, deadline, expected=result_reference)
owned_json(destination / 'RECEIPT.json', receipt)
owned_json(destination / 'RENDER-RESULT.json', result)
notes = ('Original Kick Groove Remake v4\n\n'
         'Accepted repeated four-bar intro and final-bar snare/sweep retained. The synthesized kick and regular beat fill are removed. '
         'Original drum sound and timing remain in active source sections. Weak spans receive same-song groove support. '
         'Six native attack collision windows use10ms smooth fades. One missing-anchor span uses a source bar at neighboring cadence '
         'with explicit unqualified phase; no quarter-note kicks are manufactured. '
         'Kick-focused extraction uses original drum PCM and can retain other percussion. Perfect isolation and listening quality remain unverified.\n')
(destination / 'README.md').write_text(notes)
manifest = [{'name': p.name, 'bytes': p.stat().st_size, 'sha256': file_reference(p, deadline, allow_empty=True)['sha256']}
            for p in sorted(destination.iterdir()) if p.is_file()]
archive = root / 'KICK-GROOVE-DELIVERY-V4.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for row in manifest:
        z.write(destination / row['name'], row['name'])
    z.writestr('DELIVERY-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
print(json.dumps({'status': 'complete', 'archive': file_reference(archive, deadline), 'export_count': len(exports),
                  'comparison_decoded': True, 'source_kick_donor_pcm_error': error,
                  'maximum_intro_vocal_score': receipt['qa']['maximum_vocal_score']}))
