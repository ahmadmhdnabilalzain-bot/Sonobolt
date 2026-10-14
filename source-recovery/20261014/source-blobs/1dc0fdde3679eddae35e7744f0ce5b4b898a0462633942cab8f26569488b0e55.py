"""Bounded real intro classification and listening exports using existing helpers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import zipfile


def admit_retained(contract, rows):
    admitted = []
    for row in rows:
        current = contract._proof(row)
        if contract._buffer(current['physical']) != contract._buffer(row['physical']):
            raise ValueError('Persisted original owner changed.')
        admitted.append(current)
    contract._verify(admitted)
    return admitted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine-root', type=Path, required=True)
    args = parser.parse_args()
    root = args.engine_root.resolve(strict=True)
    deadline = time.monotonic() + 570
    sys.path.insert(0, str(root / 'src'))
    sys.path.insert(0, str(root / 'operator'))
    os.environ['PYTHONPATH'] = str(root / 'src')
    for key in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_DATASETS_OFFLINE'):
        os.environ[key] = '1'
    if any(os.environ.get(k) != '2' for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')):
        raise ValueError('Existing CPU2 resource guard required.')
    from export_listening_mp3 import file_reference, observe, probe, owned_json, remaining
    from djai.prepared_set import intro_contract as C
    from djai.jobs import run_worker
    folder = root / 'intro-output'
    result_path = folder / 'RESULT.json'
    result_reference = file_reference(result_path, deadline)
    result = json.loads(result_path.read_text())
    if result.get('status') != 'complete' or result.get('schema') != 'experimental-single-song-eight-bar-intro-v1':
        raise ValueError('Genuine completed single-song intro required.')
    held = admit_retained(C, result['retained_dependencies'])
    from resolve_second_chorus import SavedInputs
    empty = SavedInputs()
    empty.proofs = {p['reference']['path']: p for p in result['empty_saved_dependencies']}
    empty.verify()
    destination = folder / 'delivery'
    destination.mkdir(exist_ok=False)
    intro = result['standalone_intro']
    import soundfile as sf
    intro_info = sf.info(intro['path'])
    intro_frames = result['copied_window']['source_end_frame'] - result['copied_window']['source_start_frame']
    if (intro_info.frames, intro_info.samplerate, intro_info.channels, intro_info.subtype) != (intro_frames, 44100, 2, 'FLOAT'):
        raise ValueError('Standalone intro header differs from actual eight-bar source span.')
    vocal = run_worker(Path(intro['path']), folder / 'qa-jobs', module='djai.vocal_worker',
                       result_name='sound-evidence.json', parameters={'model': 'cnn6', 'window_seconds': 2},
                       timeout_seconds=remaining(deadline), memory_mib=3072)
    if vocal.get('status') != 'complete' or vocal['source_sha256'] != intro['sha256']:
        raise ValueError('Actual intro classifier does not match the generated audio.')
    analysis = vocal['analysis']
    positives = [row for row in analysis['intervals'] if row['vocal_score'] >= analysis['decision_policy']['presence']]
    maximum = max((row['vocal_score'] for row in analysis['intervals']), default=None)
    exports = []
    for reference, stem in ((result['edited_track'], 'Right Now (Na Na Na) - DJAI 8 Bar Intro Edit'),
                            (intro, 'Right Now (Na Na Na) - Generated 8 Bar Intro')):
        actual = file_reference(Path(reference['path']), deadline)
        if any(actual[k] != reference[k] for k in ('path', 'bytes', 'sha256')):
            raise ValueError('Actual WAV differs from the renderer result.')
        wav = destination / (stem + '.wav')
        with Path(reference['path']).open('rb') as source, wav.open('xb') as target:
            shutil.copyfileobj(source, target, 1024 * 1024)
        if file_reference(wav, deadline)['sha256'] != reference['sha256']:
            raise ValueError('Delivery WAV copy changed.')
        mp3 = destination / (stem + '.mp3')
        command = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file,pipe',
                   '-i', str(wav), '-map', '0:a:0', '-map_metadata', '-1', '-c:a', 'libmp3lame',
                   '-b:a', '320k', '-ar', '44100', '-ac', '2', '-metadata', 'title=' + stem, str(mp3)]
        code, out, error = observe(command, deadline, destination, stem + '-encode')
        if code or error.stat().st_size:
            raise ValueError('MP3 encoding failed or emitted an error.')
        decode = ['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe',
                  '-i', str(mp3), '-map', '0:a:0', '-f', 'null', '-']
        decoded, decoded_out, decoded_error = observe(decode, deadline, destination, stem + '-decode')
        if decoded or decoded_error.stat().st_size:
            raise ValueError('Full MP3 decode failed or emitted an error.')
        metadata, seconds, probe_receipt = probe(mp3, deadline, destination, stem + '-probe')
        exports.append({'wav': file_reference(wav, deadline), 'mp3': file_reference(mp3, deadline),
                        'mp3_container_duration_seconds': seconds, 'mp3_probe': metadata,
                        'encoder_returncode': code, 'decoder_returncode': decoded,
                        'encode_stderr_bytes': error.stat().st_size, 'decode_stderr_bytes': decoded_error.stat().st_size,
                        'probe_receipt': probe_receipt})
    C._verify(held)
    empty.verify()
    file_reference(result_path, deadline, expected=result_reference)
    qa = {'method': 'existing supervised CNN6 on complete standalone eight-bar instrumental prefix',
          'vocal_worker_result': vocal, 'maximum_vocal_score': maximum,
          'positive_vocal_intervals': positives, 'vocal_residual_status': 'unknown',
          'intro_lyric_transcription': 'not requested or executed; no ASR absence claim'}
    receipt = {'schema': 'djai.single-song-intro-delivery-v1', 'status': 'complete_experimental_delivery',
               'render_result_reference': result_reference, 'intro_seconds': intro_frames / 44100,
               'edit_seconds': result['edited_track']['frames'] / 44100,
               'original_seconds': result['source_duration_seconds'], 'copy_window': result['copied_window'],
               'native_tempo_estimate': result['native_tempo_estimate'],
               'full_body_identity_check': result['full_body_identity_check'],
               'qa': qa, 'exports': exports, 'production_ready': False,
               'limitations': result['limitations'] + ['MP3 container timing includes encoder delay.']}
    owned_json(destination / 'RECEIPT.json', receipt)
    summary = ('# Right Now (Na Na Na) — generated intro\n\n'
               'The engine created an estimated eight-bar instrumental intro from this same recording.\n'
               'Drums, bass and other stems are retained; the separated vocal stem is excluded.\n'
               'The complete original song follows, with its pickup crossfaded at the intro handoff.\n\n'
               f"Intro: {receipt['intro_seconds']:.3f} seconds. Full edit: {receipt['edit_seconds']:.3f} seconds.\n\n"
               'Use the DJAI 8 Bar Intro Edit MP3 for the complete song, or Generated 8 Bar Intro for the prefix alone.\n'
               'WAV files are the authoritative native-tempo renders. MP3 exports are 320 kbps.\n\n'
               'Checks: original/canonical identity, supported predicted bar span, finite full render, true-peak protection,\n'
               'post-handoff original sample comparison, CNN6 classification, two full MP3 encode/decode checks and file hashes.\n'
               'This is experimental. Vocal leakage, predicted bar phase and subjective musical smoothness remain unverified.\n'
               'No intro ASR was run, and low classifier evidence does not prove voice absence.\n')
    with (destination / 'README.md').open('x', encoding='utf-8') as handle:
        handle.write(summary)
    members = {}
    for path in destination.iterdir():
        if path.is_file():
            members[path.name] = path
    for subtree in (root / 'analysis', root / '.runtime/verification', folder / 'qa-jobs'):
        for path in subtree.rglob('*'):
            if path.is_file() and path.suffix in ('.json', '.txt'):
                members['evidence/' + path.relative_to(root).as_posix()] = path
    members['evidence/intro-output/RESULT.json'] = result_path
    manifest = [{'name': name, 'bytes': path.stat().st_size, 'sha256': file_reference(path, deadline, allow_empty=True)['sha256']}
                for name, path in sorted(members.items())]
    with zipfile.ZipFile(root / 'DELIVERY.zip', 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in sorted(members.items()):
            remaining(deadline)
            archive.write(path, name)
        archive.writestr('DELIVERY-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
    archive_reference = file_reference(root / 'DELIVERY.zip', deadline)
    print(json.dumps({'archive': archive_reference, 'intro_seconds': receipt['intro_seconds'],
                      'edit_seconds': receipt['edit_seconds'], 'maximum_vocal_score': maximum,
                      'positive_vocal_intervals': len(positives), 'exports': len(exports)}))


if __name__ == '__main__':
    main()
