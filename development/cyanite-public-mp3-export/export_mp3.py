"""Export exactly two licensed natural ODAQ references; no model/API or DSP edits."""
import argparse, hashlib, importlib.metadata, json, os, subprocess, sys, time
from pathlib import Path
import numpy as np
import soundfile as sf

UPSTREAM_SHA = '290331ab16efb21fe308ffde0ac8bb0906f0fa76'
ACQUIRE_SHA = 'e0db2d256adeef371728c3d27ad44088ce9dc40c4830b821cafe03d84da5862e'
SUPERVISE_SHA = '195dbfc46da9900982d5a589e4f166065ad3f7b2758ae9188c8746fa1b5d13ad'
SOURCES = {'choral': ('bdf60bc5ac20b8084ea48cb72cf689a286f28ecdf36217c96a44d0d65db6d98e',
                      '67d0ac3469a14b819af80230ee02351164e673b49fde9d650f2805e30976eb11', 479994),
           'jazz': ('d78d171be762b97caff709b637c12024586ef5a37beb3fa74ecd07cf17b54480',
                    'afdd203a92ee09bcb4102adfbf77ddf31a6f86913120b5563420cf30875632db', 480000)}

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n')

def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()

def probe(executable, path):
    result = subprocess.run([str(executable), '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)],
                            capture_output=True, timeout=30, check=True)
    value = json.loads(result.stdout)
    streams = value['streams']
    assert len(streams) == 1 and streams[0]['codec_type'] == 'audio'
    assert int(streams[0]['sample_rate']) == 48000 and streams[0]['channels'] == 2
    return value

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    assert git(root, 'rev-parse', 'HEAD') == os.environ['GITHUB_SHA'] == os.environ['APPROVED_SOURCE_SHA']
    upstream = args.upstream.resolve()
    assert git(upstream, 'rev-parse', 'HEAD') == UPSTREAM_SHA
    reuse = upstream/'development/qwen-physical-defect-pilot'
    assert sha(reuse/'acquire.py') == ACQUIRE_SHA and sha(reuse/'supervise.py') == SUPERVISE_SHA
    # Reuse the pinned published source route, not the model acquisition entry point.
    sys.path.insert(0, str(upstream/'src')); sys.path.insert(0, str(reuse))
    from acquire import source_members, SOURCES as acquired_sources
    assert {r['name'] for r in acquired_sources} == set(SOURCES) and len(acquired_sources) == 2
    for row in acquired_sources:
        assert (row['sha256'], row['pcm_sha256'], row['frames']) == SOURCES[row['name']]
    frozen = {}
    for owner, names in [(root, ['development/cyanite-public-mp3-export/export_mp3.py',
                                'development/cyanite-public-mp3-export/README.md',
                                '.github/workflows/cyanite-public-mp3-export.yml']),
                         (upstream, ['development/qwen-physical-defect-pilot/acquire.py',
                                     'development/qwen-physical-defect-pilot/supervise.py',
                                     'src/djai/__init__.py', 'src/djai/jobs.py', 'src/djai/audio.py', 'src/djai/cache.py'])]:
        for name in names:
            path = owner/name
            assert path.read_bytes() == subprocess.check_output(['git', '-C', str(owner), 'show', 'HEAD:'+name])
            frozen[str(path)] = sha(path)
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    receipt = {'schema': 'cyanite-natural-public-mp3-export-v1', 'status': 'preparing',
               'head_sha': os.environ['GITHUB_SHA'], 'repository': os.environ['GITHUB_REPOSITORY'],
               'run_id': os.environ['GITHUB_RUN_ID'], 'run_attempt': os.environ['GITHUB_RUN_ATTEMPT'],
               'upstream_commit': UPSTREAM_SHA, 'source_files_sha256': frozen, 'outputs': [],
               'purpose': 'Cyanite feature visibility; not Qwen benchmark replay or audio approval',
               'input_gain_changes': False, 'input_distinction': 'Original natural references; Qwen clean controls had constant baseline gain',
               'models_or_ai_api_calls': 0, 'processing': 'Lossy MP3 encoding only; no normalization, EQ, compression, effects, resampling or trimming'}
    save(out/'EXPORT-RECEIPT.json', receipt)
    (out/'ATTRIBUTION.md').write_bytes((root/'development/cyanite-public-mp3-export/README.md').read_bytes())
    started = time.monotonic()
    try:
        source_members(out/'sources')
        ffmpeg = Path(subprocess.check_output(['which', 'ffmpeg'], text=True).strip())
        ffprobe = Path(subprocess.check_output(['which', 'ffprobe'], text=True).strip())
        receipt['runtime'] = {'python': sys.version, 'ffmpeg_path': str(ffmpeg), 'ffmpeg_sha256': sha(ffmpeg),
                              'ffprobe_path': str(ffprobe), 'ffprobe_sha256': sha(ffprobe),
                              'ffmpeg_version': subprocess.check_output([str(ffmpeg), '-version'], text=True),
                              'ffprobe_version': subprocess.check_output([str(ffprobe), '-version'], text=True),
                              'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'soundfile', 'psutil']}}
        for row in acquired_sources:
            name = row['name']; source = out/'sources'/(name+'.wav'); original_hash = sha(source)
            assert original_hash == SOURCES[name][0]
            pcm, rate = sf.read(source, dtype='float32', always_2d=True)
            assert rate == 48000 and pcm.shape == (SOURCES[name][2], 2) and np.isfinite(pcm).all()
            assert hashlib.sha256(pcm.tobytes()).hexdigest() == SOURCES[name][1]
            input_probe = probe(ffprobe, source); save(out/(name+'-source-ffprobe.json'), input_probe)
            target = out/(name+'-natural-reference.mp3')
            command = [str(ffmpeg), '-hide_banner', '-nostdin', '-loglevel', 'info', '-n', '-i', str(source),
                       '-map', '0:a:0', '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '320k',
                       '-ar', '48000', '-ac', '2', '-write_xing', '1', '-id3v2_version', '3',
                       '-metadata', 'title=ODAQ '+name+' natural reference', '-metadata', 'artist='+row['creator'], str(target)]
            result = subprocess.run(command, capture_output=True, timeout=90)
            (out/(name+'-ffmpeg.stdout')).write_bytes(result.stdout); (out/(name+'-ffmpeg.stderr')).write_bytes(result.stderr)
            assert result.returncode == 0
            output_probe = probe(ffprobe, target); assert output_probe['streams'][0]['codec_name'] == 'mp3'
            save(out/(name+'-mp3-ffprobe.json'), output_probe)
            decode_command = [str(ffmpeg), '-hide_banner', '-nostdin', '-loglevel', 'error', '-i', str(target),
                              '-map', '0:a:0', '-c:a', 'pcm_f32le', '-f', 'f32le', 'pipe:1']
            decoded = subprocess.run(decode_command, capture_output=True, timeout=30, check=True)
            assert len(decoded.stdout) == pcm.size*4, 'MP3 gapless decoded frame count changed'
            decoded_pcm = np.frombuffer(decoded.stdout, dtype='<f4').reshape(pcm.shape)
            assert np.isfinite(decoded_pcm).all() and sha(source) == original_hash
            receipt['outputs'].append({'source': row, 'source_path': str(source), 'source_sha256_before': original_hash,
                'source_sha256_after': sha(source), 'native_frames': len(pcm), 'native_rate': rate, 'native_channels': 2,
                'native_seconds': len(pcm)/rate, 'mp3_path': str(target), 'mp3_sha256': sha(target), 'mp3_bytes': target.stat().st_size,
                'decoded_mp3_frames': len(decoded_pcm), 'decoded_mp3_float32_sha256': hashlib.sha256(decoded.stdout).hexdigest(),
                'source_sample_peak': float(np.max(np.abs(pcm))), 'decoded_mp3_sample_peak': float(np.max(np.abs(decoded_pcm))),
                'ffmpeg_command': command, 'ffmpeg_exit_code': result.returncode, 'decoded_command': decode_command,
                'attribution_file': 'ATTRIBUTION.md', 'lossy_output_not_identical_pcm': True})
            save(out/'EXPORT-RECEIPT.json', receipt)
        assert len(receipt['outputs']) == 2 and all(sha(p) == h for p,h in frozen.items())
        receipt.update(status='complete', elapsed_seconds=time.monotonic()-started, source_files_unchanged=True)
    except BaseException as error:
        receipt.update(status='failed', elapsed_seconds=time.monotonic()-started, error={'type':type(error).__name__,'message':str(error)})
        raise
    finally:
        save(out/'EXPORT-RECEIPT.json', receipt)

if __name__ == '__main__':
    main()
