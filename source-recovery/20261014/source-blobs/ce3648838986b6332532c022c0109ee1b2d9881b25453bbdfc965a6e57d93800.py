"""Execute the unchanged published intro workflow using installed models."""
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path('/tmp/djai-aaliyah-intro-20261014')
os.chdir(ROOT)
sys.path.insert(0, str(ROOT/'src'))
os.environ.update(PYTHONPATH=str(ROOT/'src'), HF_HUB_OFFLINE='1',
                  TRANSFORMERS_OFFLINE='1', PYTHONDONTWRITEBYTECODE='1',
                  OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2')
from djai.cache import atomic_json, file_hash
from djai.intro_preparation import prepare_intro
from djai.quality import loudness
from djai.audio import executable
import soundfile as sf

assert subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip() == '0153f549fd9794feb34e17ad878e98252a030c6b'
source = ROOT/'source.mp3'
assert file_hash(source) == '53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47'
link = ROOT/'models'
assert not link.exists()
link.symlink_to('/workspaces/djai-engine/models', target_is_directory=True)
try:
    result = prepare_intro(source, ROOT/'output')
    atomic_json(ROOT/'NATURAL-RESULT.json', result)
    if result.get('preparation_status') != 'prepared_experimental':
        raise ValueError('Automatic intro admission refused: '+json.dumps(result.get('selection', {})))
    full = Path(result['audio']['full'])
    mp3 = ROOT/'One In A Million - eight bar intro.mp3'
    subprocess.run([executable('ffmpeg'),'-nostdin','-hide_banner','-v','error','-xerror','-n',
                    '-protocol_whitelist','file,pipe','-i',str(full),'-map','0:a:0','-vn',
                    '-map_metadata','-1','-c:a','libmp3lame','-b:a','320k',str(mp3)],
                   check=True, timeout=180)
    meter = loudness(mp3, sf.info(mp3).duration)
    receipt = {'status':'passed_engineering_policy' if meter['true_peak_dbfs']<=-1.1 else 'failed',
               'sha256':file_hash(mp3),'source_wav_sha256':file_hash(full),'levels':meter,
               'codec':'libmp3lame','requested_bitrate_kbps':320,'professional_qualified':False}
    atomic_json(ROOT/'MP3-EXPORT.json', receipt)
    if receipt['status'] != 'passed_engineering_policy':
        raise ValueError('Encoded MP3 exceeds existing peak policy.')
    print(json.dumps({'status':'rendered','intro_seconds':result['cue_output_frame']/result['sample_rate_hz'],
                      'source_cue_seconds':result['cue_source_frame']/result['sample_rate_hz'],
                      'first_lyric_delay_seconds':result['selection']['cue_selection']['onset_within_body_bar_frames']/result['sample_rate_hz'],
                      'selected_candidate_ordinal':result['selection']['selected_candidate_ordinal'],
                      'levels':meter,'professional_qualified':False}), flush=True)
finally:
    archive = ROOT/'return.zip'
    files = list((ROOT/'output').rglob('*')) if (ROOT/'output').exists() else []
    files += [ROOT/name for name in ('NATURAL-RESULT.json','MP3-EXPORT.json','One In A Million - eight bar intro.mp3') if (ROOT/name).exists()]
    identities = {}
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for path in files:
            if path.is_file():
                name = path.relative_to(ROOT).as_posix()
                identities[name] = file_hash(path)
                z.write(path, name)
        z.writestr('RETURN-HASHES.json', json.dumps(identities, indent=2))
    closed = {'status':'return_ready','path':str(archive),'bytes':archive.stat().st_size,
              'sha256':file_hash(archive),'returned_files':len(identities)}
    atomic_json(ROOT/'RETURN.json', closed)
    print(json.dumps(closed), flush=True)
