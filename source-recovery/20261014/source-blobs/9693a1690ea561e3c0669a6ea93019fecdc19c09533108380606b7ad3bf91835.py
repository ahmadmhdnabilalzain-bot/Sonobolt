"""Retain three browser-downloaded originals and probe media, without decoding."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
SONGS = (
    ('rebound', 'Rebound', 'JoshWoodward-Rebound.mp3', 'Rebound', 128),
    ('already-there', 'Already There', 'JoshWoodward-Ashes-07-AlreadyThere.mp3', 'alreadythere', 132),
    ('the-vagabond', 'The Vagabond', 'JoshWoodward-DW-05-TheVagabond.mp3', 'TheVagabond', 128),
)

def main():
    inputs = BASE / 'inputs'
    inputs.mkdir(exist_ok=False)
    rows = []
    ffprobe = ROOT / '.runtime/ffmpeg/ffprobe.exe'
    for slug, title, filename, page, bpm in SONGS:
        source = Path('C:/Users/Opera/Downloads') / filename
        size = source.stat().st_size
        if not 100000 < size < 2 * 1024**3:
            raise ValueError('Unexpected original media size')
        target = inputs / (slug + '.mp3')
        shutil.copyfile(source, target)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if digest != hashlib.sha256(source.read_bytes()).hexdigest():
            raise ValueError('Download copy identity changed')
        result = subprocess.run([str(ffprobe), '-v', 'error', '-protocol_whitelist', 'file,pipe',
            '-show_format', '-show_streams', '-of', 'json', str(target)],
            capture_output=True, timeout=30, check=True)
        probe = json.loads(result.stdout)
        duration = float(probe['format']['duration'])
        if not 30 < duration < 1200 or not any(s.get('codec_type') == 'audio' for s in probe['streams']):
            raise ValueError('Unsupported original recording')
        rows.append({'id': slug, 'title': title, 'artist': 'Josh Woodward', 'path': str(target),
            'bytes': size, 'sha256': digest, 'duration_seconds': duration, 'probe': probe,
            'source_page': 'https://www.joshwoodward.com/song/' + page,
            'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/',
            'artist_tempo_bpm_reference_only': bpm, 'artist_meter_reference_only': '4/4 Straight',
            'input_type': 'ordinary_original_vocal_recording', 'premade_instrumental_downloaded': False})
    receipt = {'schema': 'djai.three-song.acquisition.v1', 'tracks': rows,
        'human_authorization': 'Download any three tracks from internet and test them',
        'reference_metadata_is_not_engine_cue_input': True, 'manual_cue_timestamps': False,
        'audio_git_publication': False, 'qualified_mix_claimed': False}
    (BASE / 'ACQUISITION.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print(json.dumps({'acquired': len(rows), 'tracks': [{k: r[k] for k in
        ('id', 'bytes', 'sha256', 'duration_seconds')} for r in rows]}, indent=2))

if __name__ == '__main__':
    main()
