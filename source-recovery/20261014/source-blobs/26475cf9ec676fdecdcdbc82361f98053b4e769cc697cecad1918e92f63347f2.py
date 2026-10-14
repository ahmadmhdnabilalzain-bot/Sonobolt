"""Keep the accepted intro and append the exact complete original PCM song."""
import hashlib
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
sys.path[:0] = [str(Path(__file__).resolve().parent), str(root / 'src'), str(root / 'operator')]
from intro_only import append_original
from export_v3 import restore_proofs
from export_listening_mp3 import file_reference, observe, owned_json
from djai.prepared_set import intro_contract as C
from djai.scheduled_render import _scan_true_peak

result_path = root / 'remake-v4-final/RESULT.json'
result_reference = file_reference(result_path, deadline)
previous = json.loads(result_path.read_text())
held = restore_proofs(C, previous['retained_dependencies'])
lineage = json.loads((root / 'intro-output/lineage.json').read_text())
source = lineage['canonical_source_reference']
intro = previous['audio'][1]
for row in (source, intro):
    matches = [p for p in previous['retained_dependencies'] if p['path'] == row['path']]
    assert len(matches) == 1
    file_reference(Path(row['path']), deadline, expected={**row, 'physical': matches[0]['physical']})
original, rate = sf.read(source['path'], dtype='float32', always_2d=True)
prefix, intro_rate = sf.read(intro['path'], dtype='float32', always_2d=True)
assert rate == intro_rate == 44100 and len(original) == source['frames'] and len(prefix) == previous['intro_frames']
assembled = append_original(prefix, original)
folder = root / 'intro-original-v5'
folder.mkdir(exist_ok=False)
main = folder / 'Right Now (Na Na Na) - Accepted Intro and Original Song v5.wav'
preview = folder / 'Right Now (Na Na Na) - Opening Preview v5.wav'
accepted = folder / 'Right Now (Na Na Na) - Accepted Intro.wav'
first_second = folder / 'Original Decoded First Second.wav'
sf.write(main, assembled, rate, subtype='FLOAT')
sf.write(preview, assembled[:80 * rate], rate, subtype='FLOAT')
with Path(intro['path']).open('rb') as a, accepted.open('xb') as b:
    shutil.copyfileobj(a, b)
sf.write(first_second, original[:rate], rate, subtype='FLOAT')
saved, saved_rate = sf.read(main, dtype='float32', always_2d=True)
assert saved_rate == rate and np.array_equal(saved[:len(prefix)], prefix) and np.array_equal(saved[len(prefix):], original)
pcm_body_sha = hashlib.sha256(original.astype('<f4', copy=False).tobytes()).hexdigest()
pcm_output_sha = hashlib.sha256(saved[len(prefix):].astype('<f4', copy=False).tobytes()).hexdigest()
assert pcm_body_sha == pcm_output_sha
seam_jump = float(np.max(np.abs(prefix[-1] - original[0])))
peak, checked = _scan_true_peak(main, len(assembled) / rate, float(np.max(np.abs(assembled))))
assert checked == file_reference(main, deadline)['sha256']
# Original levels are retained. Report peak; never normalize the accepted intro or body.
exports = []
for wav in (main, preview):
    mp3 = wav.with_suffix('.mp3')
    code, out, err = observe(['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-n', '-i', str(wav),
                '-map', '0:a:0', '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '320k', str(mp3)],
                deadline, folder, wav.stem + '-encode')
    assert code == 0 and err.stat().st_size == 0
    code, out, err = observe(['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-i', str(mp3), '-f', 'null', '-'],
                deadline, folder, wav.stem + '-decode')
    assert code == 0 and err.stat().st_size == 0
    exports.append({'wav': file_reference(wav, deadline), 'mp3': file_reference(mp3, deadline),
                    'frames': sf.info(wav).frames, 'encoder_returncode': 0, 'decoder_returncode': 0})
old_export_path = root / 'remake-v4-final/delivery-ready/RECEIPT.json'
old_export_reference = file_reference(old_export_path, deadline)
old_exports = json.loads(old_export_path.read_text())
old_mp3 = old_exports['exports'][1]['mp3']
file_reference(Path(old_mp3['path']), deadline, expected=old_mp3)
intro_mp3 = accepted.with_suffix('.mp3')
with Path(old_mp3['path']).open('rb') as a, intro_mp3.open('xb') as b:
    shutil.copyfileobj(a, b)
code, out, err = observe(['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-i', str(intro_mp3), '-f', 'null', '-'],
                         deadline, folder, 'accepted-intro-decode')
assert code == 0 and err.stat().st_size == 0
exports.append({'wav': file_reference(accepted, deadline), 'mp3': file_reference(intro_mp3, deadline),
                'frames': len(prefix), 'encoder_returncode': None, 'copied_prior_encode': True, 'decoder_returncode': 0})
own_source = [file_reference(p, deadline) for p in sorted(Path(__file__).resolve().parent.glob('*.py'))]
C._verify(held)
file_reference(result_path, deadline, expected=result_reference)
file_reference(old_export_path, deadline, expected=old_export_reference)
receipt = {'schema': 'djai.intro-plus-original-v5', 'status': 'complete_experimental_exports',
           'original_recording': previous['original_recording'], 'canonical_source': source,
           'source_result_reference': result_reference, 'source_export_reference': old_export_reference,
           'source_intro_reference': intro, 'source_intro_mp3_reference': old_mp3,
           'operator_sources': own_source, 'exports': exports, 'first_second_reference': file_reference(first_second, deadline),
           'intro_frames': len(prefix), 'original_frames': len(original), 'full_frames': len(assembled),
           'original_start_output_frame': len(prefix), 'duration_seconds': len(assembled) / rate,
           'intro_sample_identity': True, 'original_body_sample_identity': True, 'original_body_maximum_error': 0,
           'source_body_float32_pcm_sha256': pcm_body_sha, 'delivered_body_float32_pcm_sha256': pcm_output_sha,
           'seam_adjacent_sample_jump': seam_jump, 'true_peak': peak, 'global_gain': 1.,
           'post_intro_added_kick': False, 'post_intro_added_bass': False, 'post_intro_eq': False,
           'post_intro_tempo_warp': False, 'production_ready': False,
           'limitations': ['Full decoded original retained; MP3 re-encoding is lossy.',
                          'No perceptual reviewer has been connected or calibrated.',
                          'Intro/song musical phase and perceived junction smoothness remain unverified.']}
owned_json(folder / 'RECEIPT.json', receipt)
(folder / 'README.md').write_text('Accepted Intro + Original Song v5\n\n'
    'The accepted13.92s intro WAV/MP3 is copied unchanged. The complete original decoded recording follows it. '
    'Original arrangement, dynamics, drums and vocals are preserved sample-for-sample in the WAV body. '
    'No post-intro reinforcement, EQ or tempo warping. The MP3 is a320kbps listening derivative. '
    'A calibrated audio reviewer is required before optional song-specific remakes are enabled.\n')
manifest = [{'name': p.name, 'bytes': p.stat().st_size, 'sha256': file_reference(p, deadline, allow_empty=True)['sha256']}
            for p in sorted(folder.iterdir()) if p.is_file()]
archive = root / 'INTRO-ORIGINAL-V5.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for row in manifest:
        z.write(folder / row['name'], row['name'])
    z.writestr('DELIVERY-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
print(json.dumps({'status': 'complete', 'archive': file_reference(archive, deadline), 'intro_frames': len(prefix),
     'full_frames': len(assembled), 'duration_seconds': len(assembled) / rate, 'seam_jump': seam_jump,
     'true_peak_dbfs': peak['true_peak_dbfs'], 'original_body_maximum_error': 0,
     'intro_copied_unchanged': True, 'new_mp3_encodes': 2, 'full_mp3_decodes': 3}))
