"""Tiny independent RMS/allocation receipt, not musical quality certification."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tracemalloc

import numpy as np

root = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('scratch_measurement', root/'effects.py')
effects = importlib.util.module_from_spec(spec)
spec.loader.exec_module(effects)
phase = 2*np.pi*.375*np.arange(3072)+.2
source = np.column_stack((np.sin(phase), .3*np.cos(phase)))
positions = 128.3+4*np.arange(512)
gains = np.ones(len(positions))
linear = effects.sample_cue_trajectory(source, positions, gains)
old_rms = np.sqrt(np.mean(linear**2, axis=0))
cases = []
for width in (32, 64):
    effects.sample_bandlimited_cue_trajectory(source, positions, gains, half_width=width)
    tracemalloc.start()
    output = effects.sample_bandlimited_cue_trajectory(source, positions, gains, half_width=width)
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rms = np.sqrt(np.mean(output**2, axis=0))
    reduction = 20*np.log10(old_rms/rms)
    assert np.all(reduction >= 20)
    assert peak <= 256*1024
    cases.append({'half_width': width, 'linear_rms_per_channel': old_rms.tolist(),
                  'filtered_rms_per_channel': rms.tolist(),
                  'attenuation_db_per_channel': reduction.tolist(),
                  'peak_traced_allocations_bytes': peak,
                  'retained_traced_allocations_bytes': current})
receipt = {
    'status': 'passed', 'effects_sha256': hashlib.sha256((root/'effects.py').read_bytes()).hexdigest(),
    'source_frames': len(source), 'output_frames': len(positions),
    'source_tone_cycles_per_frame': .375, 'source_frames_per_output_frame': 4,
    'maximum_single_input_array_bytes': max(source.nbytes, positions.nbytes, gains.nbytes),
    'declared_chunk_frames': effects.BANDLIMIT_CHUNK_FRAMES,
    'maximum_taps': 129,
    'conservative_chunk_array_workspace_estimate_bytes': effects.BANDLIMIT_WORKSPACE_ESTIMATE_BYTES,
    'cases': cases,
    'limitations': [
        'One constant speed and one high-frequency tone with two channel phases/amplitudes.',
        'tracemalloc peak during the warmed call includes returned audio and tracked buffers, not process RSS or previously allocated inputs.',
        'Finite-filter attenuation here does not prove universal anti-aliasing or expert turntablism.']}
(root/'signal-receipt.json').write_text(json.dumps(receipt, allow_nan=False, indent=2), encoding='utf-8')
print(json.dumps(receipt, allow_nan=False, indent=2))
