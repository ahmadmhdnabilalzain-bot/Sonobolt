"""Bounded cue-aligned junction export; all post-cue source PCM is preserved."""
import hashlib
import json
import os
from pathlib import Path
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
from cue_join import join_on_cue
from export_v3 import restore_proofs
from export_listening_mp3 import file_reference, observe, owned_json
from demo_plan import supported_bars
from djai.prepared_set import intro_contract as C
from djai.scheduled_render import _scan_true_peak

result_path = root / 'remake-v4-final/RESULT.json'
result_reference = file_reference(result_path, deadline)
previous = json.loads(result_path.read_text())
held = restore_proofs(C, previous['retained_dependencies'])
lineage = json.loads((root / 'intro-output/lineage.json').read_text())
source = lineage['canonical_source_reference']
intro, base_ref = previous['audio'][1], previous['audio'][3]
for row in (source, intro, base_ref):
    matches = [p for p in previous['retained_dependencies'] if p['path'] == row['path']]
    assert len(matches) == 1
    file_reference(Path(row['path']), deadline, expected={**row, 'physical': matches[0]['physical']})
original, rate = sf.read(source['path'], dtype='float32', always_2d=True)
prefix, intro_rate = sf.read(intro['path'], dtype='float32', always_2d=True)
base, base_rate = sf.read(base_ref['path'], dtype='float32', always_2d=True)
assert rate == intro_rate == base_rate == 44100
assert len(original) == source['frames'] and len(prefix) == len(base) == previous['intro_frames']
# Use the first complete supported local four-bar estimate, retaining contrary first anchor.
bars, beats = lineage['bar_beat_indices'], lineage['beat_frames']
candidates = [b for b in bars if b + 16 < len(beats) and supported_bars(bars, b, 4)]
assert candidates
source_entry = beats[candidates[0]]
assert source_entry == 73206, 'This measured demonstration requires the independently reviewed source cue.'
final_bar_start = len(prefix) * 7 // 8
assert final_bar_start == 537138
cue = prefix.astype('float64') - base.astype('float64')
assert np.array_equal(prefix[:final_bar_start], base[:final_bar_start])
assembled, metadata = join_on_cue(base, cue, original, source_entry, final_bar_start)
folder = root / 'cue-aligned-v6'
folder.mkdir(exist_ok=False)
main = folder / 'Right Now (Na Na Na) - Cue Aligned Intro v6.wav'
preview = folder / 'Right Now (Na Na Na) - Opening Preview v6.wav'
prepared = folder / 'Right Now (Na Na Na) - Prepared Intro v6.wav'
sf.write(main, assembled, rate, subtype='FLOAT')
sf.write(preview, assembled[:80 * rate], rate, subtype='FLOAT')
sf.write(prepared, assembled[:len(prefix)], rate, subtype='FLOAT')
saved, saved_rate = sf.read(main, dtype='float32', always_2d=True)
assert saved_rate == rate and np.array_equal(saved[:final_bar_start], prefix[:final_bar_start])
assert np.array_equal(saved[len(prefix):], original[source_entry:])
pcm_body_sha = hashlib.sha256(original[source_entry:].astype('<f4', copy=False).tobytes()).hexdigest()
pcm_output_sha = hashlib.sha256(saved[len(prefix):].astype('<f4', copy=False).tobytes()).hexdigest()
assert pcm_body_sha == pcm_output_sha
peak, checked = _scan_true_peak(main, len(assembled) / rate, float(np.max(np.abs(assembled))))
assert checked == file_reference(main, deadline)['sha256']
assert peak['true_peak_dbfs'] < -1, 'Overlap must retain headroom without normalizing the original body.'
exports = []
for wav in (main, preview, prepared):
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
own_source = [file_reference(p, deadline) for p in sorted(Path(__file__).resolve().parent.glob('*.py'))]
C._verify(held)
file_reference(result_path, deadline, expected=result_reference)
receipt = {'schema': 'djai.cue-aligned-intro-v6', 'status': 'complete_experimental_exports',
    'original_recording': previous['original_recording'], 'canonical_source': source,
    'source_result_reference': result_reference, 'source_intro_reference': intro, 'source_base_reference': base_ref,
    'operator_sources': own_source, 'exports': exports, 'intro_frames': len(prefix),
    'original_frames': len(original), 'full_frames': len(assembled), 'duration_seconds': len(assembled) / rate,
    **metadata, 'first_seven_bars_sample_identity': True, 'original_body_sample_identity': True,
    'original_body_maximum_error': 0, 'source_body_float32_pcm_sha256': pcm_body_sha,
    'delivered_body_float32_pcm_sha256': pcm_output_sha, 'true_peak': peak, 'global_gain': 1.,
    'post_intro_added_kick': False, 'post_intro_added_bass': False, 'post_intro_eq': False,
    'post_intro_tempo_warp': False, 'production_ready': False,
    'cue_selection': {'status': 'estimated_with_independent_waveform_stem_correspondence',
        'first_supported_four_bar_beat_index': candidates[0], 'source_seconds': source_entry / rate,
        'source_attack_rise_seconds': 1.663061, 'recurring_tonal_flux_seconds': [1.66893, 5.14902]},
    'limitations': ['Source musical bar-one label and perceptual smoothness are not certified.',
        'No perceptual reviewer has been connected or calibrated.', 'MP3 export is lossy.',
        'This is a bounded preparation demonstration, not production-engine integration.']}
owned_json(folder / 'RECEIPT.json', receipt)
(folder / 'README.md').write_text('Cue Aligned Intro v6\n\n'
    'Eight-bar instrumental preparation. First seven bars preserve the accepted intro PCM. '
    'Final-bar base fades beneath the protected cue effect and original startup. '
    'Original source cue1.66s lands at output13.92s, bar9. '
    'All source PCM from that cue onward is sample-identical in the WAV, with gain1. '
    'No post-cue kick, bass, EQ or tempo change. Cue is estimated; perceptual smoothness is unverified.\n')
manifest = [{'name': p.name, 'bytes': p.stat().st_size,
    'sha256': file_reference(p, deadline, allow_empty=True)['sha256']}
    for p in sorted(folder.iterdir()) if p.is_file()]
archive = root / 'CUE-ALIGNED-V6.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for row in manifest:
        z.write(folder / row['name'], row['name'])
    z.writestr('DELIVERY-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
print(json.dumps({'status': 'complete', 'archive': file_reference(archive, deadline),
    'full_frames': len(assembled), 'duration_seconds': len(assembled) / rate,
    'true_peak_dbfs': peak['true_peak_dbfs'], 'body_maximum_error': 0, 'new_mp3_encodes': 3,
    'full_mp3_decodes': 3, **metadata}))
