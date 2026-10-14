"""Windows launcher for the upstream mixer; it does not change its mixing algorithm."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime

ROOT = Path(__file__).resolve().parent


def configure_runtime():
    config = json.loads((ROOT / 'windows-install.json').read_text(encoding='utf-8-sig'))
    os.environ['PATH'] = config['ffmpegBin'] + os.pathsep + os.environ.get('PATH', '')
    for program in ('ffmpeg', 'ffprobe'):
        if not shutil.which(program):
            raise RuntimeError(f'{program} is missing from the installed runtime.')
    return config


def check_installation():
    configure_runtime()
    import librosa
    import numpy
    import scipy
    import matplotlib
    from openai import OpenAI
    from pydub import AudioSegment
    print(f'Python {sys.version.split()[0]}')
    print(f'librosa {librosa.__version__}; NumPy {numpy.__version__}; SciPy {scipy.__version__}')
    print(f'Matplotlib {matplotlib.__version__}; OpenAI and pydub import successfully')
    client = OpenAI(api_key='installation-check-not-a-real-key')
    assert callable(client.chat.completions.create)
    assert callable(client.audio.transcriptions.create)
    client.close()
    for program in ('ffmpeg', 'ffprobe'):
        result = subprocess.run([program, '-version'], capture_output=True, text=True, check=True)
        print(result.stdout.splitlines()[0])
    print('Installation check passed. No API requests were made.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.check:
        check_installation()
        return
    configure_runtime()
    songs = sorted((ROOT / 'songs').glob('*.mp3'))
    if len(songs) < 2:
        raise RuntimeError(f'Copy at least two MP3 files into {ROOT / "songs"}')
    if not os.environ.get('OPENAI_API_KEY'):
        raise RuntimeError('Launch using the AI DJ Mixer desktop shortcut to set your API key.')
    print(f'\nFound {len(songs)} MP3 files.')
    print('Start with 2-3 songs to judge the output before trying a large collection.')
    print('Your request controls song selection. Total-duration and custom chorus rules are not implemented upstream.')
    request = input('\nSong selection request [Mix all songs]: ').strip() or 'Mix all songs'

    import run_pipeline
    import waveform_visualizer
    output_dir = ROOT / 'output' / datetime.now().strftime('%Y-%m-%d_%H-%M-%S-%f')
    output_dir.mkdir(parents=True)
    waveforms = output_dir / 'waveforms'
    waveforms.mkdir()
    run_pipeline.OUTPUT_DIR = str(output_dir)
    waveform_visualizer.WAVEFORM_OUTPUT_DIR = str(waveforms)
    (output_dir / 'request.txt').write_text(request, encoding='utf-8')
    run_pipeline.run_pipeline(request)
    result = output_dir / 'mix.mp3'
    if not result.is_file() or result.stat().st_size == 0:
        raise RuntimeError('The pipeline did not produce a mix. Check the messages above.')
    print(f'\nYour mix: {result}')
    print('Review warnings above: upstream may use fallback timing if an API call fails.')
    subprocess.Popen(['explorer.exe', str(output_dir)])


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nCancelled.')
        sys.exit(130)
    except Exception as error:
        print(f'\nCould not finish: {error}', file=sys.stderr)
        sys.exit(1)
