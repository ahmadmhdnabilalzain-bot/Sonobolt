"""Offline, source-bound diagnostic export. Never edits audio or certifies music."""
import argparse
import base64
import hashlib
import html
import json
import math
from pathlib import Path
import shutil

import numpy as np
from scipy.fft import rfft, rfftfreq
import soundfile as sf

RATE, BASE, FFT, HOP = 44100, 256, 4096, 1024
MAX_FRAMES, MAX_BYTES = RATE * 1500, 64 * 1024 * 1024
ROLES = {'source', 'drums', 'bass', 'other', 'vocals', 'piano', 'guitar'}
FREQUENCIES = rfftfreq(FFT, 1 / RATE)
EDGES = np.geomspace(20, RATE / 2 + 1, 129)
SPECTRAL_BINS = np.searchsorted(EDGES, FREQUENCIES, side='right') - 1
VALID_SPECTRAL = (SPECTRAL_BINS >= 0) & (SPECTRAL_BINS < 128)
WINDOW = np.hanning(FFT)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'regular_file_required')
    require(path.stat().st_size <= MAX_FRAMES * 8 + 16 * 1024 * 1024, 'input_file_size_bound')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return {'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def read_json(path, sha=None):
    require(Path(path).stat().st_size <= 16 * 1024 * 1024, 'metadata_size_bound')
    value = identity(path)
    require(value['bytes'] <= 16 * 1024 * 1024 and (sha is None or value['sha256'] == sha), 'metadata_identity')
    return json.loads(Path(path).read_text(encoding='utf8'), parse_constant=lambda _: require(False, 'nonfinite_json'))


def integer(value):
    return type(value) is int and value >= 0


def stats(samples):
    """Columns: minimum L/R, maximum L/R, sum-squares L/R, frame count."""
    require(samples.ndim == 2 and samples.shape[1] == 2 and len(samples) and np.isfinite(samples).all(), 'finite_stereo_required')
    rows = []
    for start in range(0, len(samples), BASE):
        part = samples[start:start + BASE].astype(np.float64)
        rows.append(np.r_[part.min(axis=0), part.max(axis=0), (part * part).sum(axis=0), len(part)])
    return np.asarray(rows)


def merge(rows, factor=4):
    result = []
    for start in range(0, len(rows), factor):
        part = rows[start:start + factor]
        result.append(np.r_[part[:, :2].min(axis=0), part[:, 2:4].max(axis=0), part[:, 4:].sum(axis=0)])
    return np.asarray(result)


def encoded(array, dtype):
    values = np.asarray(array, dtype=dtype)
    require(np.isfinite(values).all(), 'nonfinite_display_data')
    return {'shape': list(values.shape), 'dtype': dtype, 'base64': base64.b64encode(values.tobytes()).decode('ascii')}


def pyramid(rows):
    levels, width = [], BASE
    while True:
        display = np.c_[rows[:, :4], np.sqrt(rows[:, 4:6] / rows[:, 6, None])]
        levels.append({'bin_frames': width, 'values': encoded(display, '<f4'), 'last_bin_frames': int(rows[-1, 6])})
        if len(rows) <= 1:
            return levels
        rows, width = merge(rows), width * 4


def spectral(samples):
    """One Hann-windowed stereo-power observation; no audio normalization."""
    require(samples.shape == (FFT, 2) and np.isfinite(samples).all(), 'spectral_geometry')
    window = WINDOW
    power = (np.abs(rfft(samples * window[:, None], axis=0)) ** 2).mean(axis=1)
    power *= 2 / (FFT * (window * window).sum())
    power[[0, -1]] *= .5
    frequencies = FREQUENCIES
    bands = [power[(frequencies >= a) & (frequencies < b)].sum() for a, b in ((20, 250), (250, 2000), (2000, RATE / 2 + 1))]
    energy = np.bincount(SPECTRAL_BINS[VALID_SPECTRAL], weights=power[VALID_SPECTRAL], minlength=128)
    db = 10 * np.log10(np.maximum(energy, 1e-12))
    return bands, np.rint(np.clip((db + 100) / 100, 0, 1) * 255).astype(np.uint8)


def measure(path, *, spectrum=False):
    all_rows, bands, tiles, pending = [], [], [], np.empty((0, 2))
    with sf.SoundFile(path) as stream:
        require(stream.samplerate == RATE and stream.channels == 2 and 0 < len(stream) <= MAX_FRAMES, 'PCM_geometry')
        frames = len(stream)
        for block in stream.blocks(blocksize=65536, dtype='float32', always_2d=True):
            require(np.isfinite(block).all() and np.abs(block).max() <= 1e6, 'finite_bounded_PCM')
            all_rows.append(stats(block))
            if spectrum:
                pending = np.concatenate((pending, block))
                while len(pending) >= FFT:
                    band, tile = spectral(pending[:FFT]); bands.append(band); tiles.append(tile)
                    pending = pending[HOP:]
        if spectrum and len(pending):
            band, tile = spectral(np.pad(pending, ((0, max(0, FFT-len(pending))), (0, 0)))[:FFT])
            bands.append(band); tiles.append(tile)
    result = {'frames': frames, 'sample_rate_hz': RATE, 'channels': 2, 'levels': pyramid(np.concatenate(all_rows))}
    if spectrum:
        result['spectrum'] = {'fft_frames': FFT, 'hop_frames': HOP, 'first_center_frame': FFT // 2,
            'window': 'symmetric_Hann', 'channel_power': 'mean_L_R_power_not_mono_sum',
            'row_edges_hz': np.geomspace(20, RATE / 2 + 1, 129).tolist(), 'display_db_range': [-100, 0],
            'meaning': 'windowed_power_per_log_frequency_bin_relative_to_full_scale_not_LUFS',
            'bands_hz': [[20, 250], [250, 2000], [2000, RATE/2]], 'band_mean_square': encoded(bands, '<f4'),
            'raster_tiles': [encoded(np.asarray(tiles[i:i+512]), '|u1') for i in range(0, len(tiles), 512)],
            'last_window_zero_padding': True}
    return result


def body_map(source, output, report):
    j, c = report['junction'], report['construction']
    start, destination, count = j['source_cue_frame'], c['intro_frames'], report['original_body_verified_frames']
    require(all(integer(v) for v in (start, destination, count)) and count > 0, 'body_map_geometry')
    if j.get('method') == 'actual_short_opening_pickup_no_fabricated_source_preroll':
        final_bar = c['final_bar_start_frame']
        require(all(integer(j[key]) for key in ('intro_frames','final_bar_start_frame','source_pickup_available_frames',
            'preroll_frames','trimmed_preroll_frames','preroll_start_output_frame','inserted_gap_frames'))
            and integer(report['cue']['cue_source_frame']) and integer(final_bar) and final_bar < destination and start < destination-final_bar
            and report['cue']['cue_source_frame'] == start and j['intro_frames'] == destination
            and j['final_bar_start_frame'] == final_bar and j['source_pickup_available_frames'] == start
            and j['preroll_frames'] == start and j['trimmed_preroll_frames'] == 0
            and j['preroll_start_output_frame'] == destination-start
            and j['base_before_final_bar_sample_identity'] is True
            and j['original_body_PCM_identity_before_global_gain'] is True, 'short_opening_body_proof_required')
    else:
        require(j.get('post_cue_PCM_identity_before_uniform_gain') is True, 'body_proof_required')
    require(j['cue_output_frame'] == destination and j['inserted_gap_frames'] == 0
            and report['single_uniform_gain_no_compression'] is True, 'body_proof_required')
    gain = report['mastering']['applied_gain_linear']
    require(type(gain) in (int, float) and math.isfinite(gain) and gain > 0, 'gain_invalid')
    with sf.SoundFile(source) as a, sf.SoundFile(output) as b:
        require(start + count <= len(a) and destination + count <= len(b), 'body_map_bounds')
        a.seek(start); b.seek(destination)
        for offset in range(0, count, 65536):
            n = min(65536, count-offset)
            expected = (a.read(n, dtype='float32', always_2d=True).astype(np.float64) * gain).astype(np.float32)
            require(np.array_equal(expected, b.read(n, dtype='float32', always_2d=True)), 'body_PCM_mismatch')
    return {'source_start_frame': start, 'output_start_frame': destination, 'frames': count,
            'single_gain': gain, 'saved_PCM_equivalence_rechecked': True, 'outside_range': 'display_only_no_playback_map'}


def markers(render_root, report, inputs):
    paths, result = {}, []
    for filename, clock in [('GRID.json', 'source'), ('OUTRO-GRID.json', 'source')]:
        path = render_root / filename
        if not path.exists():
            continue
        doc = read_json(path)
        require(doc['source_sha256'] == inputs['source']['sha256'], 'grid_source_mismatch')
        declared = report.get('grid_publication_identity') if filename == 'GRID.json' else report.get('outro_clock', {}).get('grid_identity')
        require(declared is None or identity(path) == declared, 'grid_identity_mismatch')
        paths[str(path)] = identity(path)
        for field, kind in [('beat_frames', 'estimated_beat'), ('downbeat_frames', 'estimated_bar')]:
            values = doc.get(field, [])
            require(isinstance(values, list) and all(integer(x) and x <= report['source_frames'] for x in values)
                    and all(a < b for a, b in zip(values, values[1:])), 'grid_frames_invalid')
            result.extend({'frame': x, 'clock': clock, 'kind': kind, 'provenance': filename, 'estimated': True} for x in values)
    for field, kind in [('onset_frame', 'estimated_vocal_onset'), ('cue_source_frame', 'source_cue')]:
        if field in report.get('cue', {}):
            result.append({'frame': report['cue'][field], 'clock': 'source', 'kind': kind, 'estimated': True})
    for field in ['previous_bar_frame', 'entry_frame']:
        result.append({'frame': report['outro_selection'][field], 'clock': 'source', 'kind': 'outro_'+field, 'estimated': True})
    for field in ['source_start_frame', 'source_end_frame']:
        if field in report.get('donor', {}):
            result.append({'frame': report['donor'][field], 'clock': 'source', 'kind': 'selected_donor_'+field, 'estimated': True})
    result.extend([{'frame': report['construction']['intro_frames'], 'clock': 'output', 'kind': 'generated_intro_end', 'estimated': False},
        {'frame': report['construction']['final_bar_start_frame'], 'clock': 'output', 'kind': 'generated_final_intro_bar', 'estimated': False}])
    for row in result:
        require(integer(row['frame']) and row['frame'] <= report['source_frames' if row['clock'] == 'source' else 'output_frames'], 'marker_bounds')
    return result, paths


def build_view(source, normalization, result, render_root, output, *, normalization_sha256, result_sha256, title='DJAI waveform diagnostic'):
    source, normalization, result, render_root, output = map(Path, (source, normalization, result, render_root, output))
    require(not output.exists() and output.parent.resolve() == result.parent.resolve() and output.name == 'viewer'
            and result.parent.resolve() == (render_root/'export').resolve(), 'fresh_owned_viewer_required')
    require(not normalization.parent.is_symlink() and not render_root.is_symlink() and not result.parent.is_symlink(), 'owned_directories_required')
    n, q = read_json(normalization, normalization_sha256), read_json(result, result_sha256)
    require(all(integer(v) and v > 0 for v in (n['common_frames'], n['sample_rate_hz'], n['channels'],
            q['source_frames'], q['output_frames'], q['sample_rate_hz'])), 'integer_geometry_required')
    require(set(n['files']) == ROLES and source.resolve() == (normalization.parent/'source.wav').resolve()
            and set(q['inputs']) == {'source','drums','bass','other','vocals'}, 'seven_current_roles_required')
    require(q['status'] == 'rendered_engineering_candidate' and q['musical_acceptance'] is False
            and q['professional_audio_review_passed'] is False, 'saved_candidate_required')
    paths = {role: normalization.parent/(role+'.wav') for role in ROLES}
    require(len({p.resolve() for p in paths.values()}) == 7, 'distinct_roles_required')
    before = {str(p): identity(p) for p in [normalization, result, Path(__file__), Path(__file__).with_name('viewer.js'), *paths.values()]}
    require(before[str(normalization)]['sha256'] == normalization_sha256 and before[str(result)]['sha256'] == result_sha256,
            'metadata_changed_during_admission')
    for role, path in paths.items():
        require(before[str(path)] == n['files'][role]['output_identity'], 'stem_identity_mismatch')
        require(identity(path) == q['inputs'][role] if role in q['inputs'] else role in ('piano', 'guitar'), 'render_stem_binding')
        info = sf.info(path)
        require(info.frames == n['common_frames'] == q['source_frames'] and info.channels == 2
                and info.samplerate == RATE == n['sample_rate_hz'] == q['sample_rate_hz'], 'stem_geometry_mismatch')
    audio = {name: result.parent/name for name in ('full.wav', 'full.mp3')}
    for name, path in audio.items():
        require(identity(path) == {k: q['exports'][name][k] for k in ('bytes', 'sha256')}, 'export_identity_mismatch')
        before[str(path)] = identity(path)
    mapping = body_map(source, audio['full.wav'], q)
    events, grid_paths = markers(render_root, q, q['inputs']); before.update(grid_paths)
    source_data = measure(source, spectrum=True); output_data = measure(audio['full.wav'], spectrum=True)
    require(output_data['frames'] == q['output_frames'], 'output_geometry_mismatch')
    data = {'schema': 'source_output_waveform_diagnostic_v1', 'title': str(title), 'source': source_data, 'output': output_data,
        'source_roles': {role: measure(path) for role, path in paths.items() if role != 'source'}, 'body_map': mapping,
        'markers': events, 'original_source': n['files']['source']['input_identity'],
        'original_native_geometry': n['files']['source']['native_geometry'], 'inputs': before,
        'availability': {'source_stems': 'estimated_separation_activity_not_generated_stems',
            'grid': 'estimated_report_markers' if grid_paths else 'unavailable', 'key': 'not_consumed_unavailable',
            'semantic_sections': 'not_consumed_unavailable', 'word_boundaries': 'not_consumed_unavailable'},
        'uncertainty': ['Estimated beat/bar/vocal markers are not musical truth.', 'Bands show frequency energy, not instruments.',
            'Source stems are displayed on source clock only; generated intro/outro stems are not reconstructed.',
            'Source seek works only inside the sample-verified body map; browser compressed playback has its own timing precision.'],
        'musical_acceptance': False, 'professional_audio_review_passed': False}
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    safe = payload.replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    document = page(html.escape(str(title)), safe)
    total = len(payload.encode('utf8')) + len(document.encode('utf8')) + Path(__file__).with_name('viewer.js').stat().st_size
    require(total <= MAX_BYTES - 1024 * 1024, 'viewer_payload_bound_no_truncation')
    require(all(identity(Path(p)) == expected for p, expected in before.items()), 'input_changed_during_view')
    output.mkdir()
    try:
        (output/'DATA.json').write_text(payload+'\n', encoding='utf8')
        shutil.copyfile(Path(__file__).with_name('viewer.js'), output/'viewer.js')
        (output/'index.html').write_text(document, encoding='utf8')
        require(all(identity(Path(p)) == expected for p, expected in before.items()), 'input_changed_during_publication')
        manifest = {'schema': 'waveform_diagnostic_export_v1', 'status': 'diagnostic_export_created',
            'inputs': {'result': before[str(result)], 'normalization': before[str(normalization)],
                'source': before[str(source)], 'roles': {role: before[str(path)] for role, path in paths.items()},
                'export_audio': {name: before[str(path)] for name, path in audio.items()}}, 'all_input_files': before,
            'exports_unchanged': True, 'body_map': mapping, 'source_geometry': {k: source_data[k] for k in ('frames','sample_rate_hz','channels')},
            'output_geometry': {k: output_data[k] for k in ('frames','sample_rate_hz','channels')},
            'files': {p.name: identity(p) for p in output.iterdir()}, 'producer_is_not_export_audio_producer': True,
            'musical_acceptance': False, 'professional_audio_review_passed': False}
        (output/'VIEW-MANIFEST.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf8')
        return manifest
    except Exception:
        (output/'VIEW-FAILED.json').write_text('{"status":"diagnostic_export_incomplete"}\n', encoding='utf8')
        raise


def page(title, data):
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self' file:; style-src 'unsafe-inline'; media-src 'self' file:; img-src 'self' data:">
<title>'''+title+'''</title><style>body{background:#101722;color:#e4edf5;font:16px system-ui;margin:20px auto;max-width:1400px;padding:16px}button,input{font:inherit;margin:5px;padding:8px}canvas{width:100%;height:130px;background:#172334;display:block}canvas.spectrum{height:220px}audio{width:100%}.notice{color:#ffd28e}section{border:1px solid #455166;padding:14px;margin:20px 0}p{line-height:1.5}</style>
<h1>'''+title+'''</h1><p class="notice">Diagnostic export — estimated grid and source roles, not verified musical structure or performance parity.</p>
<audio id="player" controls preload="metadata" src="../full.mp3"></audio>
<p id="summary"></p><p id="uncertainty"></p><div><button id="zoom-in">Zoom in</button><button id="zoom-out">Zoom out</button><button id="overview">Overview</button><button id="earlier">Earlier</button><button id="later">Later</button></div>
<button id="output-tab" aria-pressed="true">OUTPUT clock</button><button id="source-tab" aria-pressed="false">SOURCE clock</button>
<label>Active clock <select id="clock"><option value="output">OUTPUT</option><option value="source">SOURCE</option></select></label>
<label>Window position <input id="position" type="range" min="0" step="0.01" value="0"></label><p id="window" role="status"></p>
<p>Peaks/RMS: actual measured amplitude. Red/green/blue: relative low/mid/high frequency power, not stem identity. Spectrogram: log-frequency windowed power (−100 to 0 dB), not mel/model features.</p><main id="plots"></main>
<script id="waveform-data" type="application/json">'''+data+'''</script><script src="viewer.js"></script></html>'''


def main(argv=None):
    parser = argparse.ArgumentParser()
    for name in ('source', 'normalization', 'result', 'render-root', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('normalization-sha256', 'result-sha256'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--title', default='DJAI waveform diagnostic')
    args = vars(parser.parse_args(argv)); build_view(**args)


if __name__ == '__main__':
    main()
