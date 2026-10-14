"""Verify and publish already rendered cloud audio; no inference or encoding."""
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
RUN = Path(__file__).resolve().parent
HEAD = '0153f549fd9794feb34e17ad878e98252a030c6b'
sys.path.insert(0, str(ROOT / 'src'))

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        while chunk := f.read(1024*1024):
            h.update(chunk)
    return h.hexdigest()

def write(path, value):
    with Path(path).open('x', encoding='utf8', newline='\n') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')

archive = RUN/'return-v4.zip'
assert sha(archive) == 'df3e3994b038ca45cdeab90c324cf859b8d40eb32e80e23422d782003ba6efc7'
returned = RUN/'returned-v4'
returned.mkdir(exist_ok=False)
with zipfile.ZipFile(archive) as z:
    entries = z.infolist()
    assert len({i.filename for i in entries}) == len(entries)
    assert sum(i.file_size for i in entries) < 512*1024**2
    for i in entries:
        target = (returned/i.filename).resolve()
        assert target.is_relative_to(returned.resolve()) and i.file_size < 150*1024**2
        assert not i.is_dir() and not target.exists()
    z.extractall(returned)
identities = json.loads((returned/'RETURN-HASHES.json').read_text(encoding='utf8'))
assert set(identities) == {p.relative_to(returned).as_posix() for p in returned.rglob('*') if p.is_file()} - {'RETURN-HASHES.json'}
for name, expected in identities.items():
    assert sha(returned/name) == expected, name
raw = json.loads((returned/'render/NATURAL-RESULT.json').read_text(encoding='utf8'))
assert raw['status'] == 'complete' and raw['professional_qualified'] is False
for remote, expected in raw['supervision']['implementation_hashes'].items():
    local_name = 'src/djai/'+Path(remote).name
    blob = subprocess.check_output(['git','show',HEAD+':'+local_name], cwd=ROOT)
    assert hashlib.sha256(blob).hexdigest() == expected, local_name
    assert sha(ROOT/local_name) == expected, local_name

separation = json.loads((ROOT/'.runtime/el-haraka-intro-20261014/final-local-separation.json').read_text(encoding='utf8'))
assert sha(separation['source']) == raw['source_sha256'] == separation['source_sha256']
assert sha(separation['canonical_path']) == separation['canonical_sha256']
for stem in separation['stems']:
    assert sha(stem['path']) == stem['sha256'], stem['name']
result = json.loads(json.dumps(raw))
for role, remote in raw['audio'].items():
    matches = list((returned/'render').rglob(Path(remote).name))
    assert len(matches) == 1
    result['audio'][role] = str(matches[0])
    assert sha(matches[0]) == raw['output_sha256'][Path(remote).name]

utility = ROOT/'.runtime/el-haraka-intro-20261014/delivery.py'
spec = importlib.util.spec_from_file_location('existing_delivery', utility)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
audit, full, intro, canonical = module.independent_audit(result, separation)
assert audit['technical_contract_passed'] is True, audit
import soundfile as sf
from djai.intro_preparation import _verify_canonical_source, audit_intro_handoff
_verify_canonical_source(Path(separation['source']), canonical, sf.info(canonical))
handoff = audit_intro_handoff(full, result['cue_output_frame'])
assert handoff['status'] == 'passed_engineering_policy', handoff
assert handoff['meter']['source_sha256'] == sha(full)

mp3_source = RUN/'corrected.mp3'
export = json.loads((RUN/'MP3-EXPORT.json').read_text(encoding='utf8'))
assert sha(mp3_source) == export['sha256'] == 'cda4bc35917592ded7d6c3920fdf3b982afcf7ef8cfd5b556545763768175377'
assert sha(full) == export['source_wav_sha256']
from djai.quality import loudness
meter = loudness(mp3_source, sf.info(mp3_source).duration)
assert meter['status'] == 'measured' and meter['true_peak_dbfs'] <= -1.1
assert meter['true_peak_dbfs'] == export['levels']['true_peak_dbfs']

folder = ROOT/'demo-output/el-haraka-vocal-entry-corrected-20261014'
folder.mkdir(exist_ok=False)
mp3 = folder/'El Haraka de - corrected vocal entry intro.mp3'
wav = folder/'El Haraka de - corrected vocal entry intro.wav'
shutil.copyfile(mp3_source, mp3)
shutil.copyfile(full, wav)
assert sha(mp3) == export['sha256'] and sha(wav) == export['source_wav_sha256']
export['path'] = str(mp3)
export['measured_encoded_file'] = meter
export['verification_location'] = 'Fresh local measurement of cloud-encoded bytes; no local rendering or encoding.'
write(folder/'mp3-export-receipt.json', export)
write(folder/'independent-audit.json', audit)
write(folder/'preparation-rebound.json', result)
write(folder/'delivery-evidence.json', {
    'status': 'complete', 'professional_qualified': False,
    'published_source_commit': HEAD, 'archive_sha256': sha(archive),
    'verified_return_files': len(identities),
    'source_original_decode_verified': True, 'source_media_preserved': True,
    'preparation': result, 'independent_audit': audit, 'fresh_handoff': handoff,
    'encoded_delivery': export,
    'raw_remote_receipts': str(returned),
    'limitations': ['Cue and grid remain model estimates.',
                    'This audit verifies engineering contracts, not professional listening quality.',
                    'Stem artifacts, vocal leakage and lead-vocal semantics remain unqualified.']})
page = module.render_page(folder, wav, mp3, result, handoff, meter)
# Add a visible estimate marker without implying certified timing.
delay = result['selection']['cue_selection']['onset_within_body_bar_frames']/result['sample_rate_hz']
note = '<p>Estimated first lyric: %.3f seconds, %.3f seconds after the eight-bar intro.</p>' % (result['cue_output_frame']/result['sample_rate_hz']+delay, delay)
page = page.replace('<h2>Measured levels and handoff</h2>', note+'<h2>Measured levels and handoff</h2>')
with (folder/'waveform.html').open('x', encoding='utf8', newline='\n') as f:
    f.write(page)
assert sha(separation['source']) == raw['source_sha256']
summary = {'status': 'passed_actual_audio_delivery_checks', 'checked_at': datetime.now(timezone.utc).isoformat(),
           'return_file_count': len(identities), 'source_implementation_modules': len(raw['supervision']['implementation_hashes']),
           'source_original_decode_verified': True, 'body_pcm_identity': audit['evidence']['post_cue_float32_pcm_identity'],
           'repeat_pcm_identity': audit['evidence']['repeated_pre_effect_pcm_identity'], 'gap_frames': raw['junction']['inserted_gap_frames'],
           'fresh_handoff_status': handoff['status'], 'momentary_delta_lu': handoff['momentary_delta_lu'],
           'short_term_delta_lu': handoff['short_term_delta_lu'],
           'encoded_lufs': meter['integrated_lufs'], 'encoded_true_peak_dbtp': meter['true_peak_dbfs'],
           'intro_seconds': result['cue_output_frame']/result['sample_rate_hz'], 'first_lyric_delay_estimate_seconds': delay,
           'mp3': str(mp3), 'wav': str(wav), 'waveform': str(folder/'waveform.html'), 'professional_qualified': False}
write(RUN/'DELIVERY-CHECK.json', summary)
print(json.dumps(summary, ensure_ascii=True))
