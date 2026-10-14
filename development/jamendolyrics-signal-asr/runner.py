"""Paired unchanged Turbo decoding: original mix versus aligned HDEMUCS vocals.

Auxiliary diagnostic only. No cue policy, rendering, model tuning or delivery.
All six outcomes and both signal predictions are sealed before human timing CSVs.
"""
import argparse
import hashlib
import html
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import zipfile

PARENT = '086ff3dfda74fcbbb7a9867237808dcde916f24d'
QUALIFIED = '8994e3b9d9f7501951bf69232c6539e4cd85d370'
PATHS = {'.github/workflows/jamendolyrics-signal-asr.yml', 'development/jamendolyrics-signal-asr/runner.py'}
CATALOG = 'development/jamendolyrics-first-cue/catalog.json'
CATALOG_SHA = '71998455d390f39bbd778b37781efbe9882cb3a29eb083cfa272f8251c894116'
RATE = 16000
MAX_METADATA = 64 * 1024**2
MAX_LEAF = 4 * 1024**2
BASELINE_ARTIFACT = 11913474331
BASELINE_RUN = 38600224992
BASELINE_BYTES = 2846049
BASELINE_SHA = 'fa9042e1928f677e2f7b48d92fd7bfde49231955888b248e74c902c0c35cbe73'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def physical(path):
    value = Path(path).lstat()
    if not stat.S_ISREG(value.st_mode) or Path(path).is_symlink():
        raise ValueError('Direct regular evidence file required')
    return tuple(getattr(value, key) for key in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink', 'st_mode'))


def parents(path):
    result = []
    for parent in Path(path).absolute().parents:
        value = parent.lstat()
        if parent.is_symlink() or not stat.S_ISDIR(value.st_mode):
            raise ValueError('Direct evidence ancestors required')
        result.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return tuple(result)


def retain(path, proofs):
    path = Path(path).absolute()
    before = physical(path)
    ancestor = parents(path)
    proof = (before, ancestor, sha(path))
    if physical(path) != before or parents(path) != ancestor:
        raise ValueError('Evidence changed during capture')
    if str(path) in proofs and proofs[str(path)] != proof:
        raise ValueError('Original evidence owner changed; no rebasing')
    proofs[str(path)] = proof
    return {'path': str(path), 'sha256': proof[2], 'bytes': before[2]}


def prove(proofs):
    for path, proof in proofs.items():
        if physical(path) != proof[0] or parents(path) != proof[1] or sha(path) != proof[2]:
            raise ValueError('Original retained evidence changed')


def schedule(frames):
    if isinstance(frames, bool) or not isinstance(frames, int) or frames <= 0:
        raise ValueError('Positive decoded frame count required')
    return [(start, min(start + 30 * RATE, frames, 120 * RATE))
            for start in range(0, min(frames, 120 * RATE), 30 * RATE)]


def project(words, start, end):
    if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= 120 * RATE):
        raise ValueError('Original bounded slice clock required')
    result = []
    for word in words:
        first, last = word['start_seconds'], word['end_seconds']
        if (isinstance(first, bool) or isinstance(last, bool) or not isinstance(first, (int, float))
                or not isinstance(last, (int, float)) or not math.isfinite(first) or not math.isfinite(last)
                or not 0 <= first <= last <= (end - start) / RATE):
            raise ValueError('Word outside its original local decoded clock')
        result.append({**word, 'local_start_seconds': first, 'local_end_seconds': last,
                       'start_seconds': start / RATE + first, 'end_seconds': start / RATE + last})
    return result


def check_alignment(canonical, stems):
    if canonical['samplerate'] != 44100 or canonical['channels'] != 2 or canonical['frames'] <= 0:
        raise ValueError('Original canonical geometry differs')
    if set(stems) != {'vocals', 'drums'}:
        raise ValueError('Required same-source stems missing')
    for row in stems.values():
        if (row['sample_rate_hz'], row['channels'], row['frames'], row['time_origin_seconds']) != (44100, 2, canonical['frames'], 0):
            raise ValueError('Stem clock/coverage differs; never shift or pad')


def display_spectrum(audio, np):
    """Average channel POWER; opposing stereo polarity must not erase energy."""
    if audio.ndim != 2 or len(audio) < 1024 or not np.isfinite(audio).all():
        raise ValueError('Finite multichannel display PCM required')
    window = np.hanning(1024)
    framed = np.lib.stride_tricks.sliding_window_view(audio, 1024, axis=0)[::256]
    amplitude = np.fft.rfft(framed * window, axis=-1) / window.sum()
    magnitude = np.sqrt(np.mean(np.abs(amplitude)**2, axis=1))
    return 20 * np.log10(np.maximum(magnitude, 1e-8))


def display_time_edges(start_frame, frame_count):
    if not isinstance(start_frame, int) or not isinstance(frame_count, int) or start_frame < 0 or frame_count < 1:
        raise ValueError('Original STFT frame coordinates required')
    first_center = (start_frame + (1024 - 1) / 2) / 44100
    last_center = (start_frame + (frame_count - 1) * 256 + (1024 - 1) / 2) / 44100
    return first_center - 128 / 44100, last_center + 128 / 44100


def self_checks():
    # Prospective software checks only; the workflow executes these on Ubicloud.
    assert schedule(120 * RATE) == [(0, 480000), (480000, 960000), (960000, 1440000), (1440000, 1920000)]
    assert schedule(90 * RATE + 19)[-1] == (90 * RATE, 90 * RATE + 19)
    word = {'start_seconds': 1.25, 'end_seconds': 2.5, 'text': 'pickup', 'score': .8}
    projected = project([word], 60 * RATE, 90 * RATE)[0]
    assert projected['start_seconds'] == 61.25 and projected['end_seconds'] == 62.5 and projected['local_start_seconds'] == 1.25
    try:
        project([{**word, 'end_seconds': 31}], 0, 30 * RATE)
    except ValueError:
        pass
    else:
        raise AssertionError('Foreign local clock accepted')
    canonical = {'samplerate': 44100, 'channels': 2, 'frames': 44100}
    stem = {'sample_rate_hz': 44100, 'channels': 2, 'frames': 44100, 'time_origin_seconds': 0}
    check_alignment(canonical, {'vocals': stem, 'drums': stem})
    try:
        check_alignment(canonical, {'vocals': {**stem, 'time_origin_seconds': 1}, 'drums': stem})
    except ValueError:
        pass
    else:
        raise AssertionError('Shifted stem admitted')
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        leaf = Path(folder) / 'owned.json'
        leaf.write_bytes(b'unchanged')
        proofs = {}
        retain(leaf, proofs)
        moved = Path(folder) / 'original.json'
        leaf.rename(moved)
        leaf.write_bytes(b'unchanged')
        try:
            retain(leaf, proofs)
        except ValueError:
            pass
        else:
            raise AssertionError('Same-byte replacement adopted')
    import numpy as np
    tone = np.sin(2 * np.pi * np.arange(2048) / 64)
    together = display_spectrum(np.column_stack((tone, tone)), np)
    opposed = display_spectrum(np.column_stack((tone, -tone)), np)
    assert np.array_equal(together, opposed) and float(together.max()) > -7
    left, right = display_time_edges(60 * 44100, 5)
    assert abs((left + 128 / 44100) - (60 + 511.5 / 44100)) < 1e-12
    assert abs((right - 128 / 44100) - (60 + (4 * 256 + 511.5) / 44100)) < 1e-12
    return ['four_original_windows', 'partial_tail_not_padded', '60s_projection_pickup_preserved',
            'foreign_clock_refused', 'aligned_stems', 'shifted_stem_refused', 'same_byte_foreign_owner_refused',
            'display_inphase_antiphase_equal_power', 'actual_STFT_center_edge_clock']


def retrieve_baseline(work, C):
    """Once-only approved small official artifact; never parse scored SUMMARY."""
    repository = 'ahmadmhdnabilalzain-bot/djai-engine'
    def api(endpoint):
        completed = subprocess.run(['gh', 'api', endpoint], capture_output=True, timeout=120)
        if completed.returncode:
            raise ValueError('Official baseline metadata request failed; capability URLs omitted')
        return json.loads(completed.stdout)
    metadata = api(f'repos/{repository}/actions/artifacts/{BASELINE_ARTIFACT}')
    run = api(f'repos/{repository}/actions/runs/{BASELINE_RUN}')
    if (metadata['id'] != BASELINE_ARTIFACT or metadata['size_in_bytes'] != BASELINE_BYTES
            or metadata.get('digest') != 'sha256:' + BASELINE_SHA or metadata.get('expired')
            or metadata['workflow_run']['id'] != BASELINE_RUN or run['head_sha'] != PARENT
            or run['run_attempt'] != 1 or run['conclusion'] != 'success'):
        raise ValueError('Exact baseline artifact/run binding differs')
    archive = work / 'ORIGINAL-BASELINE-METADATA.zip'
    with archive.open('xb') as stream:
        completed = subprocess.run(['gh', 'api', f'repos/{repository}/actions/artifacts/{BASELINE_ARTIFACT}/zip'],
                                   stdout=stream, stderr=subprocess.PIPE, timeout=120)
    if completed.returncode or archive.stat().st_size != BASELINE_BYTES or sha(archive) != BASELINE_SHA:
        raise ValueError('Original official baseline archive differs or download failed')
    grids = []
    with zipfile.ZipFile(archive) as zipped:
        if len(zipped.namelist()) != 177 or len(set(zipped.namelist())) != 177 or zipped.testzip() is not None:
            raise ValueError('Original baseline member inventory/CRC differs')
        for item in zipped.infolist():
            if not item.filename.endswith('/intro-rhythm.json'):
                continue
            if item.file_size > MAX_LEAF:
                raise ValueError('Bounded original grid metadata exceeded')
            raw = zipped.read(item)
            value = json.loads(raw)
            grids.append({'archive_member': item.filename, 'original_bytes_sha256': hashlib.sha256(raw).hexdigest(), 'report': value})
    C.atomic(work / 'BASELINE-ESTIMATED-GRIDS.json', {'artifact_id': BASELINE_ARTIFACT, 'run_id': BASELINE_RUN,
        'head': PARENT, 'archive_sha256': BASELINE_SHA, 'only_rhythm_members_parsed': True, 'grids': grids})


def diagnostic_view(case, canonical, stems, voice, pairs, grids, C, guard):
    """Actual PCM spectrograms; independent score traces are not waveforms."""
    centers = voice['frame_centers_seconds']
    scores = voice['author_smoothed_scores']
    if len(centers) != len(scores):
        raise ValueError('Original voice score clock differs')
    earliest = next((float(t) for t, score in zip(centers, scores) if score > .51 and t < 120), None)
    picture = {'status': 'unavailable', 'anchor': earliest, 'anchor_kind': 'earliest original Veracity threshold crossing; not human onset',
               'beat_grid_status': 'reused original estimated grids' if grids else 'unavailable', 'reference_timings_used': False}
    if earliest is not None and importlib.util.find_spec('matplotlib') is not None:
        import numpy as np
        import soundfile as sf
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        paths = [canonical, Path(stems['vocals']['path']), Path(stems['drums']['path'])]
        start = max(0, round((earliest - 5) * 44100))
        end = min(stems['vocals']['frames'], 120 * 44100, round((earliest + 15) * 44100))
        figure, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True, sharey=True)
        for ax, path, name in zip(axes, paths, ('original mixture', 'HDEMUCS vocals', 'HDEMUCS drums')):
            guard()
            with sf.SoundFile(path) as reader:
                reader.seek(start)
                audio = reader.read(end - start, dtype='float32', always_2d=True)
            if len(audio) != end - start or not np.isfinite(audio).all():
                raise ValueError('Bounded plot PCM unavailable')
            db = display_spectrum(audio, np)
            left, right = display_time_edges(start, len(db))
            image = ax.imshow(db.T, origin='lower', aspect='auto', vmin=-100, vmax=0,
                              extent=(left, right, -44100 / 2048, 22050 + 44100 / 2048), cmap='magma')
            ax.set_ylim(0, 8000)
            ax.set_ylabel(name + '\nHz')
            ax.axvline(earliest, color='cyan', linewidth=.7)
            for grid in grids:
                for beat in grid['report']['analysis']['rhythm'].get('beats_seconds', []):
                    if start / 44100 <= beat <= end / 44100:
                        ax.axvline(beat, color='white', alpha=.25, linewidth=.3)
                for downbeat in grid['report']['analysis']['rhythm'].get('downbeats_seconds', []):
                    if start / 44100 <= downbeat <= end / 44100:
                        ax.axvline(downbeat, color='lime', alpha=.5, linewidth=.7)
        axes[-1].set_xlabel('Decoded source seconds; shared absolute PCM scale, no lane gain')
        figure.colorbar(image, ax=list(axes), label='dB relative to PCM amplitude1; fixed[-100,0]')
        figure.savefig(case / 'diagnostic-spectrogram.png', dpi=100)
        plt.close(figure)
        picture.update(status='saved', start_seconds=start / 44100, end_seconds=end / 44100,
                       shared_amplitude_reference=1, shared_db_limits=[-100, 0], lane_gain_applied=False,
                       channel_combination='square root of mean per-channel STFT power',
                       STFT={'window_frames': 1024, 'hop_frames': 256, 'padding': False,
                             'first_center_seconds': left + 128 / 44100, 'last_center_seconds': right - 128 / 44100},
                       context_seconds_before_after=[5, 15], grid_status='estimated alternatives; not accepted musical bar grid')
    C.atomic(case / 'DIAGNOSTIC-VIEW.json', picture)
    # Bounded layer view includes actual score points and word rectangles, never a fake waveform.
    points = [(t, voice['raw_scores'][i], scores[i]) for i, t in enumerate(centers) if t <= 120]
    svg = ['<svg viewBox="0 0 1200 320" role="img" aria-labelledby="layers-title layers-desc"><title id="layers-title">Original voice score traces and paired word spans</title><desc id="layers-desc">X is decoded source seconds0 to120. Gray raw and blue author-smoothed scores are not waveform lanes. A original word spans are at140, B vocals at220. Purple beat and orange downbeat marks are estimated alternatives, not an accepted musical bar grid.</desc>']
    for index, key in ((1, 'raw'), (2, 'author_smoothed')):
        joined = ' '.join(f'{t * 10:.2f},{100 - score * 80:.2f}' for t, *values in points for score in [values[index - 1]])
        svg.append(f'<polyline fill="none" stroke="{"gray" if index == 1 else "blue"}" stroke-width=".5" points="{joined}"/>')
    for lane, y in (('A_original', 140), ('B_vocals', 220)):
        for pair in pairs:
            for word in pair[lane]['projected_words']:
                svg.append(f'<rect x="{word["start_seconds"] * 10:.2f}" y="{y}" width="{max(.1,(word["end_seconds"]-word["start_seconds"])*10):.2f}" height="24" fill="none" stroke="green"><title>{html.escape(str(word.get("text", "")))}</title></rect>')
    for index, grid in enumerate(grids):
        for beat in grid['report']['analysis']['rhythm'].get('beats_seconds', []):
            if 0 <= beat <= 120:
                svg.append(f'<line x1="{beat*10:.2f}" x2="{beat*10:.2f}" y1="{280+index*10}" y2="{290+index*10}" stroke="purple"/>')
        for downbeat in grid['report']['analysis']['rhythm'].get('downbeats_seconds', []):
            if 0 <= downbeat <= 120:
                svg.append(f'<line x1="{downbeat*10:.2f}" x2="{downbeat*10:.2f}" y1="{277+index*10}" y2="{293+index*10}" stroke="orange"/>')
    svg.append('</svg>')
    body = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Original evidence diagnostic</title><style>body{font-family:system-ui;max-width:1000px;margin:1rem auto;padding:0 1rem}img{max-width:100%;height:auto}.layers{overflow-x:auto}svg{display:block;width:100%;min-width:800px;height:auto}</style><h1>Original voice scores / paired ASR word spans</h1><p>Gray=raw, blue=author-smoothed; A original at140 / B vocals at220; purple beats/orange downbeats are original estimated grid alternatives, not accepted musical bars. x is source seconds0..120. Scores are uncalibrated; these are not waveform lanes. No GT used. No cue approved.</p><div class="layers">' + ''.join(svg) + '</div>'
    if picture['status'] == 'saved':
        body += '<img src="diagnostic-spectrogram.png" alt="Actual original/vocals/drums PCM spectrograms with shared fixed scale">'
    (case / 'diagnostic.html').write_text(body, encoding='utf-8')


def run_case(row, work, C, F, guard_source):
    case = work / 'cases' / row['case_id']
    case.mkdir()
    proofs = {}
    start = time.monotonic()
    deadline = start + 600
    result = {'case_id': row['case_id'], 'status': 'started', 'pairs': [], 'production_cue_changed': False,
              'professional_qualified': False, 'model_calls': {'separation': 0, 'original_voice': 0, 'A': 0, 'B': 0}}
    def guard():
        guard_source()
        prove(proofs)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Original shared600s case deadline exhausted')
        return min(600, remaining)
    try:
        if row['known_embedded_rights_conflict'] is not None:
            result.update(status='rights_refused', rights_conflict=row['known_embedded_rights_conflict'])
            return result
        rights = json.loads((work / 'PUBLISHER-RIGHTS.json').read_bytes())
        matches = [r for r in rights['rows'] if r['Filepath'] == row['publisher_key_value']]
        if len(matches) != 1 or F.family(matches[0]['LicenseType']) != row['license_family']:
            raise ValueError('Original publisher rights family differs')
        result['rights'] = {'publisher_csv_sha256': rights['sha256'], 'family': row['license_family'],
                           'version': None, 'edited_audio_delivery_authorized': False}
        import numpy as np
        import soundfile as sf
        from djai.audio import decode_file, native_decoded_timeline
        from djai.jobs import run_worker
        from djai.separation import separate
        from djai.intro_worker import voice_intervals
        source = case / 'source.mp3'
        C.acquire(row['audio']['url'], source, 40 * 1024**2)
        F.bound(source, row['audio'])
        source_ref = retain(source, proofs)
        result['source_reference'] = source_ref
        result['encoded_geometry'] = C.probe(source, minimum=90, maximum=600)
        result['native_decoded_clock'] = native_decoded_timeline(source, expected_sha256=source_ref['sha256'])
        baseline_path = work / 'BASELINE-ESTIMATED-GRIDS.json'
        retain(baseline_path, proofs)
        grids = [g for g in json.loads(baseline_path.read_bytes())['grids'] if g['report']['source_sha256'] == source_ref['sha256']]
        for grid in grids:
            actual, old = result['native_decoded_clock']['source_timeline'], grid['report']['source_timeline']
            if any(actual[k] != old[k] for k in ('frames', 'sample_rate_hz', 'channels')):
                raise ValueError('Original baseline grid native/source clock differs')
        result['reused_estimated_grids'] = grids
        result['model_calls']['separation'] += 1
        separated = separate(source, case / 'separation', segment_seconds=2, model='hdemucs', timeout_seconds=guard(), memory_mib=3072)
        if separated['source_sha256'] != source_ref['sha256'] or separated['status'] != 'complete':
            raise ValueError('Separation source/result differs')
        canonical = C.within(separated['canonical_path'], case)
        info = sf.info(canonical)
        stems = {s['name']: s for s in separated['stems'] if s['name'] in ('vocals', 'drums')}
        check_alignment({'samplerate': info.samplerate, 'channels': info.channels, 'frames': info.frames}, stems)
        if sha(canonical) != separated['canonical_sha256']:
            raise ValueError('Original canonical hash differs')
        retain(canonical, proofs)
        for stem in stems.values():
            path = C.within(stem['path'], case)
            if sha(path) != stem['sha256']:
                raise ValueError('Original stem hash differs')
            retain(path, proofs)
        result['separation_reference'] = separated
        result['model_calls']['original_voice'] += 1
        voice = run_worker(source, case / 'voice', module='djai.veracity_activity_worker', result_name='voice-activity.json',
                           parameters={}, timeout_seconds=guard(), memory_mib=3072)
        if voice['source_sha256'] != source_ref['sha256'] or voice['status'] != 'complete':
            raise ValueError('Independent original voice association differs')
        C.atomic(case / 'ORIGINAL-VOICE.json', voice)
        retain(case / 'ORIGINAL-VOICE.json', proofs)
        result['original_voice_intervals'] = voice_intervals(voice, 44100, info.frames, min(info.frames, 120 * 44100))
        decoded = {}
        for lane, signal in (('A_original', source), ('B_vocals', Path(stems['vocals']['path']))):
            guard()
            path = case / (lane + '-16k.wav')
            decode_file(signal, path, sample_rate=RATE, channels=1)
            geometry = sf.info(path)
            if geometry.samplerate != RATE or geometry.channels != 1 or geometry.subtype != 'FLOAT':
                raise ValueError('Same mono16k input geometry required')
            decoded[lane] = {'path': path, 'frames': geometry.frames, 'reference': retain(path, proofs)}
        if decoded['A_original']['frames'] != decoded['B_vocals']['frames']:
            raise ValueError('Resampled signal clocks differ; no trimming/padding')
        result['decoded_input_references'] = {k: v['reference'] for k, v in decoded.items()}
        for index, (first, last) in enumerate(schedule(decoded['A_original']['frames'])):
            pair = {'window_index': index, 'source_start_frame_16k': first, 'source_end_frame_16k': last,
                    'start_seconds': first / RATE, 'end_seconds': last / RATE}
            result['pairs'].append(pair)
            for lane in ('A_original', 'B_vocals'):
                guard()
                path = case / f'{lane}-{index}.wav'
                with sf.SoundFile(decoded[lane]['path']) as reader:
                    reader.seek(first)
                    samples = reader.read(last - first, dtype='float32')
                if len(samples) != last - first or not np.isfinite(samples).all():
                    raise ValueError('Incomplete original slice')
                with sf.SoundFile(path, mode='x', samplerate=RATE, channels=1, subtype='FLOAT') as writer:
                    writer.write(samples)
                input_ref = retain(path, proofs)
                label = 'A' if lane == 'A_original' else 'B'
                result['model_calls'][label] += 1
                observed = run_worker(path, case / 'probes', module='djai.turbo_probe_worker', result_name='turbo-probe.json',
                                      parameters={'checkpoint_profile': 'prequantized-int8'}, timeout_seconds=guard(), memory_mib=3072)
                if observed['source_sha256'] != input_ref['sha256'] or observed['status'] != 'complete':
                    raise ValueError('Probe source/result differs')
                if observed['canonical']['frames'] != last - first or observed['canonical']['sample_rate_hz'] != RATE:
                    raise ValueError('Probe local frame clock differs from exact submitted window')
                expected = {'language': None, 'task': 'transcribe', 'word_timestamps': True, 'temperature': 0,
                            'beam_size': 3, 'condition_on_previous_text': False, 'vad_filter': False}
                if observed['configuration']['decoding_parameters'] != expected:
                    raise ValueError('Paired decoder configuration changed')
                words = [word for segment in observed['accepted_segments'] for word in segment['words']]
                saved = case / f'{lane}-{index}-OBSERVED.json'
                C.atomic(saved, observed)
                pair[lane] = {'input_reference': input_ref, 'result_reference': retain(saved, proofs),
                              'projected_words': project(words, first, last), 'model': observed['model'],
                              'configuration': observed['configuration'], 'local_clock': observed['source_timeline']}
                guard()
            if pair['A_original']['model'] != pair['B_vocals']['model'] or pair['A_original']['configuration'] != pair['B_vocals']['configuration']:
                raise ValueError('Signal-only model/configuration differs')
        diagnostic_view(case, canonical, stems, voice, result['pairs'], grids, C, guard)
        result.update(status='paired_diagnostic_complete', no_signal_gain_applied=True, no_shift_padding_or_overlap=True)
        guard()
        return result
    except Exception as error:
        result.update(status='failed', error_type=type(error).__name__,
                      reason='Original bounded signal experiment failed; persisted worker results/logs retained')
        return result
    finally:
        guard_source()
        prove(proofs)
        result['elapsed_seconds'] = time.monotonic() - start
        result['effective_case_limit_seconds'] = 600
        C.atomic(case / 'CASE-SUMMARY.json', result)
        evidence = {str(p.relative_to(case)): sha(p) for p in sorted(case.rglob('*'))
                    if p.is_file() and p.suffix in ('.json', '.log', '.txt', '.html', '.png')}
        C.atomic(work / (row['case_id'] + '-PREDICTIONS-SEALED.json'), {'case_id': row['case_id'], 'files': evidence})


def finalize(work, catalog, C, F, guard_source):
    seals, cases = [], []
    for row in catalog['references']:
        case = work / 'cases' / row['case_id']
        seal = work / (row['case_id'] + '-PREDICTIONS-SEALED.json')
        value = json.loads(seal.read_bytes())
        if value['case_id'] != row['case_id'] or any(sha(case / name) != h for name, h in value['files'].items()):
            raise ValueError('Original terminal predictions changed or missing')
        seals.append({'case_id': row['case_id'], 'sha256': sha(seal)})
        cases.append(json.loads((case / 'CASE-SUMMARY.json').read_bytes()))
    C.atomic(work / 'ALL-SIX-PREDICTIONS-SEALED.json', {'cases': seals})
    all_sealed = sha(work / 'ALL-SIX-PREDICTIONS-SEALED.json')
    scores = []
    # The first annotation acquisition/parse occurs only after BOTH signal predictions for ALL cases.
    for row, case in zip(catalog['references'], cases):
        score = {'case_id': row['case_id'], 'status': case['status'], 'scope_ambiguity': row['reference_scope_ambiguity']}
        if row['known_embedded_rights_conflict'] is None:
            raw = work / (row['case_id'] + '-reference.csv')
            try:
                C.acquire(row['word_annotation']['url'], raw, MAX_LEAF)
                F.bound(raw, row['word_annotation'])
                truth = F.first_reference(raw.read_bytes(), predictions_sealed=True)
                score['human_first_lexical_word'] = truth
                for lane in ('A_original', 'B_vocals'):
                    words = [w for pair in case['pairs'] for w in pair.get(lane, {}).get('projected_words', [])]
                    score[lane] = {'first_word': words[0] if words else None,
                                   'first_word_kind': 'first accepted model word proxy; possible caption; not baseline lexical projection',
                                   'signed_first_word_error_seconds': words[0]['start_seconds'] - truth['start_seconds'] if words else None,
                                   'complete_signal': case['status'] == 'paired_diagnostic_complete'}
            except Exception as error:
                score.update(evaluation_status='unavailable', evaluation_error_type=type(error).__name__)
        scores.append(score)
    export = work / 'export'
    export.mkdir()
    used = 0
    for path in sorted(work.rglob('*')):
        if export in path.parents or not path.is_file() or path.suffix not in ('.json', '.log', '.txt', '.html', '.png'):
            continue
        size = path.stat().st_size
        if size > MAX_LEAF or used + size > MAX_METADATA:
            raise ValueError('Original compact evidence bound exceeded; no silent omissions')
        used += size
        C.copy_checked(path, export / path.relative_to(work), work)
    guard_source()
    if sha(work / 'ALL-SIX-PREDICTIONS-SEALED.json') != all_sealed:
        raise ValueError('All-six terminal seal changed')
    summary = {'status': 'paired_evaluation_completed', 'fixed_denominator': 6, 'eligible_denominator': 5,
        'source_parent': PARENT, 'cases': cases, 'scores': scores, 'all_six_prediction_seal_sha256': all_sealed,
        'reference_parse_after_all_signal_predictions': True, 'only_experiment_variable': 'original mixture versus aligned HDEMUCS vocals',
        'professional_or_musical_qualified': False, 'audio_returned': False, 'cue_policy_changed': False,
        'scope_limits': ['Known/exposed development references', 'First lexical word is not first phonation',
            'Paired error metric is first accepted model word versus human first lexical word; accepted captions are retained, no baseline lexical-caption filter is applied',
            'Separate probe worker reloads the same model each window; compare A/B, not exact baseline bit identity',
            'Aligned resampling geometry is not independently calibrated encoded/player delay',
            'Voice thresholds/spectrograms/word scores do not certify effects, phrase or cue quality']}
    size = len((json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode())
    if size > MAX_LEAF or used + size > MAX_METADATA:
        raise ValueError('Final summary exceeds preserved compact evidence bounds')
    C.atomic(export / 'SUMMARY.json', summary)
    guard_source()
    print(json.dumps({'completed': True, 'statuses': [c['status'] for c in cases], 'audio_returned': False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-root', type=Path)
    parser.add_argument('--case', choices=[f'case{i:02d}' for i in range(1, 7)])
    parser.add_argument('--initialize', action='store_true')
    parser.add_argument('--finalize', action='store_true')
    parser.add_argument('--retrieve-baseline', action='store_true')
    parser.add_argument('--self-check', action='store_true')
    args = parser.parse_args()
    if args.self_check:
        print(json.dumps({'software_controls': self_checks(), 'model_audio_calls': 0}))
        return 0
    if args.work_root is None or sum((bool(args.case), args.initialize, args.finalize, args.retrieve_baseline)) != 1:
        raise ValueError('Exactly one pilot stage and work root required')
    root = Path(__file__).resolve().parents[2]
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    if head != os.environ.get('GITHUB_SHA') or head != os.environ.get('APPROVED_SOURCE_SHA'):
        raise ValueError('Exact reviewed source required')
    if subprocess.check_output(['git', 'rev-parse', 'HEAD^'], cwd=root, text=True).strip() != PARENT:
        raise ValueError('Exact086 auxiliary parent required')
    subprocess.run(['git', 'merge-base', '--is-ancestor', QUALIFIED, PARENT], cwd=root, check=True)
    if set(subprocess.check_output(['git', 'diff', '--name-only', PARENT, head], cwd=root, text=True).splitlines()) != PATHS:
        raise ValueError('Unexpected source scope')
    if subprocess.check_output(['git', 'diff', '--name-only', QUALIFIED, head, '--', 'src', 'tests'], cwd=root, text=True).strip():
        raise ValueError('Canonical source/tests changed')
    if sha(root / CATALOG) != CATALOG_SHA:
        raise ValueError('Parent fixed catalogue changed')
    catalog = json.loads((root / CATALOG).read_bytes())
    if (catalog['fixed_denominator'] != 6 or [r['case_id'] for r in catalog['references']] != [f'case{i:02d}' for i in range(1, 7)]
            or len({r['audio']['sha256'] for r in catalog['references']}) != 6):
        raise ValueError('Frozen six source identities changed')
    C = load(root / 'development/natural-intro-corpus-current/driver.py', 'original_corpus_helpers')
    F = load(root / 'development/jamendolyrics-first-cue/runner.py', 'original_reference_helpers')
    for name, row in catalog['reused_files'].items():
        F.bound(root / name, row)
    members = sorted(root.joinpath('src').rglob('*.py')) + sorted(root.joinpath('tests').rglob('*.py'))
    if len(list(root.joinpath('src').rglob('*.py'))) != 121 or len(list(root.joinpath('tests').rglob('*.py'))) != 134:
        raise ValueError('Original121/134 membership differs')
    members += [root / p for p in sorted(PATHS | set(catalog['reused_files']) | {CATALOG, 'development/jamendolyrics-first-cue/runner.py'})]
    held = {}
    for path in members:
        retain(path, held)
    def guard_source():
        C.verify_git_source(root, head)
        if sorted(root.joinpath('src').rglob('*.py')) + sorted(root.joinpath('tests').rglob('*.py')) != members[:255]:
            raise ValueError('Original source membership changed')
        prove(held)
    work = args.work_root.absolute()
    if args.initialize:
        if work.exists() or work.is_symlink() or shutil.disk_usage(work.parent).free < 13 * 1024**3:
            raise ValueError('Fresh work root and preserved13GiB reservation required')
        work.mkdir()
        (work / 'cases').mkdir()
        C.atomic(work / 'CONFIGURATION.json', {'head': head, 'parent': PARENT, 'qualified_software_ancestor': QUALIFIED,
            'catalog_sha256': CATALOG_SHA, 'fixed_ids': [r['case_id'] for r in catalog['references']],
            'signal_only': True, 'window_seconds': 30, 'maximum_coverage_seconds': 120,
            'case_guard_seconds': 600, 'original_complete_request_ceiling_seconds': 1800, 'memory_mib': 3072,
            'workers': 1, 'delivery': 'none; exact versioned edited-delivery rights unconfirmed'})
        import csv
        import io
        publisher = work / 'publisher.csv'
        C.acquire(catalog['publisher_csv']['url'], publisher, MAX_LEAF)
        F.bound(publisher, catalog['publisher_csv'])
        C.atomic(work / 'PUBLISHER-RIGHTS.json', {'sha256': sha(publisher),
            'rows': list(csv.DictReader(io.StringIO(publisher.read_text(encoding='utf-8-sig'))))})
    else:
        configuration = json.loads((work / 'CONFIGURATION.json').read_bytes())
        if configuration['head'] != head or configuration['catalog_sha256'] != CATALOG_SHA or work.is_symlink():
            raise ValueError('Original run/source configuration differs')
        sys.path.insert(0, str(root / 'src'))
        if args.retrieve_baseline:
            retrieve_baseline(work, C)
        elif args.case:
            row = next(r for r in catalog['references'] if r['case_id'] == args.case)
            run_case(row, work, C, F, guard_source)
        else:
            finalize(work, catalog, C, F, guard_source)
    guard_source()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
