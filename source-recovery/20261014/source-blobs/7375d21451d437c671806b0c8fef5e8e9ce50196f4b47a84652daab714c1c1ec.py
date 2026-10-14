"""Export the actual full-track remake, comparison and source-bound diagnostics."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import zipfile


def restore_proofs(contract, rows):
    restored = []
    for row in rows:
        if row['bytes']:
            current = contract._proof(row)
        else:
            path = Path(row['path'])
            if path.name not in {'backend-stdout.txt', 'backend-stderr.txt'}:
                raise ValueError('Empty receipts are limited to actual native backend logs.')
            physical = contract._stamp(path)
            if physical[2] != 0 or contract._file_hash(path) != row['sha256']:
                raise ValueError('Original empty native log changed.')
            current = {'path': str(path), 'bytes': 0, 'sha256': row['sha256'], 'physical': physical}
        if contract._buffer(current['physical']) != contract._buffer(row['physical']):
            raise ValueError('Persisted original owner changed.')
        restored.append(current)
    contract._verify(restored)
    return restored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine-root', type=Path, required=True)
    args = parser.parse_args()
    root = args.engine_root.resolve(strict=True)
    deadline = time.monotonic() + 570
    sys.path[:0] = [str(root / 'src'), str(root / 'operator'), str(root / 'operator_v2_full')]
    os.environ['PYTHONPATH'] = str(root / 'src')
    for key in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_DATASETS_OFFLINE'):
        os.environ[key] = '1'
    if any(os.environ.get(k) != '2' for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')):
        raise ValueError('Existing CPU2 resource guard required.')
    from export_listening_mp3 import file_reference, observe, probe, owned_json, remaining
    from resolve_second_chorus import SavedInputs
    from djai.prepared_set import intro_contract as C
    from djai.jobs import run_worker
    from energy_remake import band
    import numpy as np
    import soundfile as sf
    folder = root / 'remake-v2-full'
    result_path = folder / 'RESULT.json'
    result_ref = file_reference(result_path, deadline)
    result = json.loads(result_path.read_text())
    if result.get('status') != 'complete' or result.get('schema') != 'experimental-djai-energy-remake-v2':
        raise ValueError('Actual full-track remake required.')
    held = restore_proofs(C, result['retained_dependencies'])
    empty = SavedInputs()
    empty.proofs = {p['reference']['path']: p for p in result['empty_saved_dependencies']}
    empty.verify()
    destination = folder / 'delivery'
    destination.mkdir(exist_ok=False)
    intro = result['audio'][1]
    vocal = run_worker(Path(intro['path']), folder / 'qa-jobs', module='djai.vocal_worker',
                       result_name='sound-evidence.json', parameters={'model': 'cnn6', 'window_seconds': 2},
                       timeout_seconds=remaining(deadline), memory_mib=3072)
    if vocal.get('status') != 'complete' or vocal['source_sha256'] != intro['sha256']:
        raise ValueError('Actual classifier does not match prepared EQ intro.')
    diagnostics = []
    old_path = root / 'intro-output/native-edit/right-now-8bar-intro-edit.wav'
    previous = json.loads((root / 'intro-output/RESULT.json').read_text())
    old_reference = previous['edited_track']
    if file_reference(old_path, deadline)['sha256'] != old_reference['sha256']:
        raise ValueError('Original v1 comparison changed.')
    with sf.SoundFile(old_path) as old, sf.SoundFile(result['audio'][0]['path']) as revised:
        for decision in result['decisions']:
            lo, hi = decision['target_start_frame'], decision['target_end_frame']
            first = result['original_ingress_frame'] + lo
            old.seek(first); revised.seek(first)
            a = old.read(hi - lo, dtype='float64', always_2d=True)
            b = revised.read(hi - lo, dtype='float64', always_2d=True)
            old_low = float(np.sqrt(np.mean(band(a, 44100, 25, 260) ** 2)))
            new_low = float(np.sqrt(np.mean(band(b, 44100, 25, 260) ** 2)))
            diagnostics.append({'source_start_seconds': lo / 44100, 'source_end_seconds': hi / 44100,
                                'v1_actual_lowband_rms': old_low, 'v2_actual_lowband_rms': new_low,
                                'lowband_ratio': new_low / max(old_low, 1e-10),
                                'rendered_donor_bass_rms': decision['rendered_donor_bass_rms'],
                                'harmonic_score': decision['harmonic_score'],
                                'native_bass_ownership': decision['native_bass_ownership'],
                                'native_kick_ownership': decision['native_kick_ownership']})
    exports = []
    for reference in result['audio']:
        source = Path(reference['path'])
        actual = file_reference(source, deadline)
        if any(actual[k] != reference[k] for k in ('path', 'bytes', 'sha256')):
            raise ValueError('Published remake WAV identity changed.')
        wav = destination / source.name
        with source.open('rb') as reader, wav.open('xb') as writer:
            shutil.copyfileobj(reader, writer, 1024 * 1024)
        mp3 = wav.with_suffix('.mp3')
        command = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file,pipe',
                   '-i', str(wav), '-map', '0:a:0', '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '320k', str(mp3)]
        code, out, error = observe(command, deadline, destination, source.stem + '-encode')
        if code or error.stat().st_size:
            raise ValueError('Remake MP3 encoding failed.')
        decode = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(mp3), '-f', 'null', '-']
        decoded, decoded_out, decoded_error = observe(decode, deadline, destination, source.stem + '-decode')
        if decoded or decoded_error.stat().st_size:
            raise ValueError('Full remake MP3 decode failed.')
        metadata, seconds, probe_receipt = probe(mp3, deadline, destination, source.stem + '-probe')
        exports.append({'wav': file_reference(wav, deadline), 'mp3': file_reference(mp3, deadline),
                        'frames': reference['frames'], 'wav_duration_seconds': reference['frames'] / 44100,
                        'encoder_returncode': code, 'decoder_returncode': decoded,
                        'encode_stderr_bytes': error.stat().st_size, 'decode_stderr_bytes': decoded_error.stat().st_size,
                        'mp3_container_duration_seconds': seconds, 'probe_receipt': probe_receipt})
    comparison = destination / 'Right Now (Na Na Na) - Previous v1 Opening.mp3'
    command = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file,pipe',
               '-i', str(old_path), '-t', '80', '-map', '0:a:0', '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '320k', str(comparison)]
    code, out, error = observe(command, deadline, destination, 'previous-opening-encode')
    if code or error.stat().st_size:
        raise ValueError('Comparison-only excerpt encoding failed.')
    decode = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(comparison), '-f', 'null', '-']
    decoded, out, error = observe(decode, deadline, destination, 'previous-opening-decode')
    if decoded or error.stat().st_size:
        raise ValueError('Comparison excerpt decode failed.')
    before = [d for d in diagnostics if d['source_start_seconds'] < 30]
    floor_ratio = [d['rendered_donor_bass_rms'] / result['reference_bass_rms'] for d in diagnostics]
    summary = {'first_30_source_seconds_median_lowband_ratio_v2_to_v1': float(np.median([d['lowband_ratio'] for d in before])),
               'minimum_selected_bass_ratio_to_target': min(floor_ratio),
               'median_selected_bass_ratio_to_target': float(np.median(floor_ratio)),
               'harmonic_score_minimum': min(d['harmonic_score'] for d in diagnostics),
               'harmonic_score_median': float(np.median([d['harmonic_score'] for d in diagnostics])),
               'interpretation': 'Actual frequency-band and component diagnostics; not perceptual quality scores.'}
    receipt = {'status': 'complete_experimental_remake_exports', 'schema': 'djai.energy-remake-delivery-v2',
               'result_reference': result_ref, 'exports': exports,
               'previous_opening_comparison': file_reference(comparison, deadline),
               'intro_frames': result['intro_frames'], 'handoff_start_seconds': result['handoff_start_seconds'],
               'handoff_end_seconds': result['handoff_end_seconds'], 'handoff_supported_bars': 4,
               'support_source_end_seconds': result['support_original_end_seconds'], 'intro_eq': result['intro_eq'],
               'global_constant_attenuation': result['global_constant_attenuation'],
               'true_peak_published': result['true_peak_published'],
               'post_support_original_identity_max_error': result['post_support_original_identity_max_error'],
               'qa': {'worker': vocal, 'maximum_vocal_score': max(r['vocal_score'] for r in vocal['analysis']['intervals']),
                      'residual_voice_status': 'unknown', 'intro_asr': 'not run'},
               'energy_summary': summary, 'actual_bar_diagnostics': diagnostics, 'production_ready': False,
               'limitations': result['limitations']}
    C._verify(held); empty.verify(); file_reference(result_path, deadline, expected=result_ref)
    owned_json(destination / 'RECEIPT.json', receipt)
    owned_json(destination / 'RENDER-RESULT.json', result)
    notes = ('# Right Now — DJAI Energy Remake v2\n\n'
             'Full song with an eight-bar instrumental intro, a four-bar harmonic handoff, '
             'and independent kick/bass reinforcement of weak sections throughout the song.\n\n'
             'Intro mids: -6dB; highs: -3dB; low band and bass stem retained. '
             'Bass donor phrases are selected from the real separated song by per-beat harmonic comparison, '
             'aligned using RubberBand and balanced to a bounded energy target. '
             'Real low-band drum sample attacks are replayed on predicted beats. Strong original components retain ownership.\n\n'
             'Original vocals/residual and full source frame coverage retained. The original ending follows the final support release.\n\n'
             'Listen to Opening Preview v2 and Previous v1 Opening for the comparison. '
             'WAVs are authoritative; MP3s are 320kbps listening exports.\n\n'
             'Beat/chord suitability and audible smoothness are estimates. Residual vocal absence and exact pitch/phase remain unverified.\n')
    with (destination / 'README.md').open('x', encoding='utf-8') as handle:
        handle.write(notes)
    members = {p.name: p for p in destination.iterdir() if p.is_file()}
    for base in (folder / 'qa-jobs', root / '.runtime/verification', root / 'operator_v2_full'):
        for path in base.rglob('*'):
            if path.is_file() and path.suffix in {'.json', '.txt', '.py'}:
                members['evidence/' + path.relative_to(root).as_posix()] = path
    members['evidence/export_remake.py'] = Path(__file__).resolve()
    manifest = [{'name': name, 'bytes': p.stat().st_size, 'sha256': file_reference(p, deadline, allow_empty=True)['sha256']}
                for name, p in sorted(members.items())]
    archive = root / 'REMAKE-DELIVERY-V2.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
        for name, path in sorted(members.items()):
            remaining(deadline); z.write(path, name)
        z.writestr('DELIVERY-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'archive': file_reference(archive, deadline), 'energy_summary': summary,
                      'maximum_intro_vocal_score': receipt['qa']['maximum_vocal_score'], 'mp3_exports': len(exports) + 1}), flush=True)


if __name__ == '__main__':
    main()
