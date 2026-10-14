import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import soundfile as sf
from djai.intro_preparation import prepare_intro
from djai.cache import file_hash
from djai.audio import executable, _hidden
from djai.quality import loudness

root = Path.cwd()
runtime = root / '.runtime/intro-build-20261014'
out = root / 'demo-output/mamma-mia-smooth-levels-final-20261014'
source = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/Mamma Mia.mp3')
analysis = root / '.runtime/intro-build-20261013/mamma-returned/analysis'
if not out.exists():
    result = prepare_intro(source, out, separation_path=analysis/'local-separation.json', grid_path=analysis/'grid.json')
else:
    result = json.loads((runtime/'mamma-final-result.json').read_text())
    assert file_hash(source) == result['source_sha256']
    for path in result['audio'].values():
        assert file_hash(Path(path)) == result['output_sha256'][Path(path).name]
(runtime/'mamma-final-result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
assert result['preparation_status'] == 'prepared_experimental'
assert result['handoff_levels']['status'] == 'passed_engineering_policy'
spec = importlib.util.spec_from_file_location('independent_audit', root/'development/intro-independent-review-20261013/audit.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
canonical = json.loads((analysis/'local-separation.json').read_text())['canonical_path']
report = audit.audit_intro(Path(result['audio']['full']), Path(result['audio']['intro']), Path(canonical),
                          result['cue_source_frame'], result['construction']['phrase_frames'],
                          result['construction']['final_bar_start_frame'])
(runtime/'final-v2-saved-audio-audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
assert report['technical_contract_passed'], report
mp3 = out/'Mamma Mia - smooth melody and matched levels.mp3'
if not mp3.exists():
    subprocess.run([executable('ffmpeg'), '-nostdin', '-hide_banner', '-v', 'error', '-xerror',
                    '-i', result['audio']['full'], '-map', '0:a:0', '-c:a', 'libmp3lame', '-b:a', '320k', str(mp3)],
                   check=True, timeout=120, **_hidden())
levels = loudness(mp3, sf.info(mp3).duration)
assert levels['status'] == 'measured' and levels['true_peak_dbfs'] <= -1.1
export = {'status': 'measured', 'file_sha256': file_hash(mp3), 'meter': levels,
          'peak_ceiling_dbfs': -1.1, 'passed': True, 'lossy_derivative': True}
(runtime/'final-v2-mp3-export-audit.json').write_text(json.dumps(export, indent=2), encoding='utf-8')
old = root/'demo-output/mamma-mia-smooth-levels-20261014'
old_result = json.loads((runtime/'mamma-smooth-result.json').read_text())
# WAV container metadata can differ; waveform reuse requires identical samples.
import numpy as np
with sf.SoundFile(old_result['audio']['full']) as first, sf.SoundFile(result['audio']['full']) as second:
    assert (first.frames, first.samplerate, first.channels) == (second.frames, second.samplerate, second.channels)
    for block in first.blocks(blocksize=16384, dtype='float32', always_2d=True):
        assert np.array_equal(block, second.read(len(block), dtype='float32', always_2d=True))
html = (old/'waveform.html').read_text(encoding='utf-8')
html = html.replace(Path(old_result['audio']['full']).relative_to(old).as_posix(),
                    Path(result['audio']['full']).relative_to(out).as_posix())
(out/'waveform.html').write_text(html, encoding='utf-8')
for name in ('evidence.json',):
    if (old/name).exists():
        shutil.copy2(old/name, out/name)
(out/'evidence.json').write_text(json.dumps({'preparation': result, 'independent_audit': report,
                                           'mp3_export': export}, indent=2), encoding='utf-8')
print(json.dumps({'status': result['status'], 'mp3': str(mp3), 'wav': result['audio']['full'],
                  'levels': result['construction']['level_matching'],
                  'handoff_M': result['handoff_levels']['momentary_delta_lu'],
                  'handoff_S': result['handoff_levels']['short_term_delta_lu'],
                  'output': result['output_loudness'], 'export': export,
                  'independent_audit': report['status']}, indent=2))
