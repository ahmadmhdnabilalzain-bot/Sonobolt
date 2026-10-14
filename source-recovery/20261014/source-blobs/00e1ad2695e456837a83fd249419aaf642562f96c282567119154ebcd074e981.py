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
    sys.path[:0] = [str(root / 'src'), str(root / 'operator'), str(root / 'operator_v3')]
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
    folder = root / 'remake-v3'
    result_path = folder / 'RESULT.json'
    result_ref = file_reference(result_path, deadline)
    result = json.loads(result_path.read_text())
    if result.get('status') != 'complete' or result.get('schema') != 'experimental-djai-neutral-continuous-kick-v3':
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
    diagnostics = result['kick_audit']
    old_path = root / 'previous-v2-opening.mp3'
    if file_reference(old_path, deadline)['sha256'] != '88e28cd62ee30ca251335b4f8984668f28f36f691b1a98d29a9f9b763bcdb980':
        raise ValueError('Previous v2 comparison changed.')
    base = sf.read(result['audio'][3]['path'], dtype='float32', always_2d=True)[0]
    prepared = sf.read(result['audio'][1]['path'], dtype='float32', always_2d=True)[0]
    half = len(base) // 2
    cue_start = round(result['cue_start_seconds'] * 44100)
    if not np.array_equal(base[:half], base[half:]) or not np.array_equal(base[:cue_start], prepared[:cue_start]):
        raise ValueError('Actual base repetition or cue mask failed.')
    kick_audio = sf.read(result['audio'][4]['path'], dtype='float32', always_2d=True)[0]
    published_kick_peaks = []
    for pulse in diagnostics['pulses']:
        first = pulse['frame']; last = min(len(kick_audio), first + 2205)
        peak = float(np.max(np.abs(kick_audio[first:last])))
        if peak < .28:
            raise ValueError('Published kick attack floor failed.')
        published_kick_peaks.append(peak)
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
    comparison = destination / 'Right Now (Na Na Na) - Previous v2 Opening.mp3'
    with old_path.open('rb') as a, comparison.open('xb') as b:
        shutil.copyfileobj(a, b)
    decode = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(comparison), '-f', 'null', '-']
    decoded, out, error = observe(decode, deadline, destination, 'previous-opening-decode')
    if decoded or error.stat().st_size:
        raise ValueError('Comparison excerpt decode failed.')
    summary = {'base_halves_sample_identical': True, 'cue_only_in_final_bar': True,
               'kick_pulses_rechecked_on_published_wav': len(published_kick_peaks),
               'minimum_published_kick_attack_peak': min(published_kick_peaks),
               'required_kick_attack_peak': .28, 'kick_contrast_median': result['kick_contrast_median'],
               'kick_contrast_minimum': result['kick_contrast_minimum'],
               'interpretation': 'Actual PCM and component attack checks; not listening acceptance.'}
    receipt = {'status': 'complete_experimental_remake_exports', 'schema': 'djai.neutral-intro-delivery-v3',
               'result_reference': result_ref, 'exports': exports,
               'previous_opening_comparison': file_reference(comparison, deadline),
               'intro_frames': result['intro_frames'], 'handoff_start_seconds': result['handoff_start_seconds'],
               'handoff_end_seconds': result['handoff_end_seconds'], 'handoff_supported_bars': 4,
               'support_source_end_seconds': result['support_original_end_seconds'], 'intro_eq': result['intro_eq'],
               'global_constant_attenuation': result['global_constant_attenuation'],
               'true_peak_published': result['true_peak_published'],
               'selected_four_bar_source': result['selected_four_bar_source'],
               'cue_start_seconds': result['cue_start_seconds'], 'generated_tail_frames': result['generated_tail_frames'],
               'qa': {'worker': vocal, 'maximum_vocal_score': max(r['vocal_score'] for r in vocal['analysis']['intervals']),
                      'residual_voice_status': 'unknown', 'intro_asr': 'not run'},
               'structural_summary': summary, 'kick_audit': diagnostics, 'production_ready': False,
               'limitations': result['limitations']}
    C._verify(held); empty.verify(); file_reference(result_path, deadline, expected=result_ref)
    owned_json(destination / 'RECEIPT.json', receipt)
    owned_json(destination / 'RENDER-RESULT.json', result)
    notes = 'Neutral Intro and Continuous Kick v3\n\nOne four-bar groove repeated exactly twice. OTHER and vocal stems omitted. Separate final-bar snare roll and sweep. Clear synthesized kick never switched off by native energy or handoff. Bass support remains source-derived. Original source retained as a contribution; persistent kicks intentionally modify the ending. Component checks do not certify musical quality or audible suitability.\n'
    with (destination / 'README.md').open('x', encoding='utf-8') as handle:
        handle.write(notes)
    members = {p.name: p for p in destination.iterdir() if p.is_file()}
    for base in (folder / 'qa-jobs', root / '.runtime/verification', root / 'operator_v3'):
        for path in base.rglob('*'):
            if path.is_file() and path.suffix in {'.json', '.txt', '.py'}:
                members['evidence/' + path.relative_to(root).as_posix()] = path
    members['evidence/export_remake.py'] = Path(__file__).resolve()
    manifest = [{'name': name, 'bytes': p.stat().st_size, 'sha256': file_reference(p, deadline, allow_empty=True)['sha256']}
                for name, p in sorted(members.items())]
    archive = root / 'REMAKE-DELIVERY-V3.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
        for name, path in sorted(members.items()):
            remaining(deadline); z.write(path, name)
        z.writestr('DELIVERY-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'archive': file_reference(archive, deadline), 'structural_summary': summary,
                      'maximum_intro_vocal_score': receipt['qa']['maximum_vocal_score'], 'encoded_mp3_exports': len(exports),
                      'comparison_copied_and_decoded': True}), flush=True)


if __name__ == '__main__':
    main()
