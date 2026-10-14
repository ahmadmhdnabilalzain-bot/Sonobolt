"""Publish verified cloud-rendered Aaliyah audio; never infer, render or encode."""
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import shutil
import stat
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
RUN = Path(__file__).resolve().parent
HEAD = '0153f549fd9794feb34e17ad878e98252a030c6b'
REMOTE = '/tmp/djai-aaliyah-intro-20261014'
SOURCE = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/ytmp3free.cc_one-in-a-million-youtubemp3free.org.mp3')
SOURCE_SHA = '53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47'
DEST = ROOT/'demo-output/one-in-a-million-intro-20261014'
MAX_JSON = 32*1024**2
sys.path.insert(0, str(ROOT/'src'))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024*1024):
            h.update(chunk)
    return h.hexdigest()


def read(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            check(key not in result, 'Duplicate JSON key.')
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('Nonfinite JSON value: '+value)
    with Path(path).open('rb') as stream:
        payload = stream.read(MAX_JSON+1)
    check(len(payload) <= MAX_JSON, 'JSON exceeds bounded allowance.')
    result = json.loads(payload.decode('utf8'), object_pairs_hook=unique, parse_constant=invalid)
    check(isinstance(result, dict), 'JSON object required.')
    return result


def write(path, value):
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n'
    check(len(payload.encode('utf8')) <= MAX_JSON, 'Output JSON exceeds bounded allowance.')
    with Path(path).open('x', encoding='utf8', newline='\n') as stream:
        stream.write(payload)


def rebind(value, returned):
    if isinstance(value, dict):
        return {rebind(k, returned): rebind(v, returned) for k, v in value.items()}
    if isinstance(value, list):
        return [rebind(item, returned) for item in value]
    if isinstance(value, str):
        if value == REMOTE+'/source.mp3':
            return str(SOURCE)
        if value.startswith(REMOTE+'/'):
            path = (returned/value[len(REMOTE)+1:]).resolve()
            check(path.is_relative_to(returned.resolve()), 'Rebound path escapes return root.')
            return str(path)
    return value


def main():
    check(not DEST.exists(), 'Delivery destination already exists; refusing overwrite.')
    check(sha(SOURCE) == SOURCE_SHA, 'Original source identity differs.')
    archive = RUN/'return.zip'
    returned = RUN/'returned'
    closed = read(RUN/'RETURN.json')
    check(closed.get('status') == 'return_ready' and closed.get('path') == REMOTE+'/return.zip', 'Unexpected cloud return receipt.')
    check(archive.stat().st_size == closed['bytes'] and sha(archive) == closed['sha256'], 'Return ZIP identity differs.')
    check(not returned.exists(), 'Return folder already exists; refusing overwrite.')
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        check(len(entries) <= 1000 and sum(i.file_size for i in entries) <= 1024**3, 'Archive exceeds bounded allowance.')
        names = []
        for item in entries:
            pure = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            check(not item.is_dir() and not pure.is_absolute() and not any(p in ('', '.', '..') for p in pure.parts), 'Unsafe ZIP path.')
            check('\\' not in item.filename and ':' not in item.filename and not stat.S_ISLNK(mode), 'Unsafe ZIP path or symlink.')
            check(item.file_size <= 150*1024**2 and not item.flag_bits & 1, 'Oversize or encrypted ZIP entry.')
            check((returned/item.filename).resolve().is_relative_to(returned.resolve()), 'ZIP path escapes return root.')
            names.append(item.filename.casefold())
        check(len(set(names)) == len(names), 'Duplicate archive destination.')
        returned.mkdir()
        z.extractall(returned)
    identities = read(returned/'RETURN-HASHES.json')
    actual_names = {p.relative_to(returned).as_posix() for p in returned.rglob('*') if p.is_file()}-{'RETURN-HASHES.json'}
    check(set(identities) == actual_names and len(identities) == closed['returned_files'], 'Return file population differs.')
    for name, expected in identities.items():
        check(sha(returned/name) == expected, 'Returned file identity differs: '+name)
    raw = read(returned/'NATURAL-RESULT.json')
    check(raw.get('status') == 'complete' and raw.get('preparation_status') == 'prepared_experimental'
          and raw.get('professional_qualified') is False and raw.get('source_sha256') == SOURCE_SHA,
          'Automatic preparation refused or incomplete; cannot publish approved audio.')
    implementation = raw['supervision']['implementation_hashes']
    expected_modules = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', HEAD, 'src/djai'], cwd=ROOT, text=True).splitlines()
    expected_modules = {name for name in expected_modules if name.endswith('.py')}
    remote_names = {name[len(REMOTE)+1:] for name in implementation if name.startswith(REMOTE+'/')}
    check(len(implementation) == 121 and remote_names == expected_modules, 'Implementation population differs from published 121 modules.')
    for remote, expected in implementation.items():
        name = remote[len(REMOTE)+1:]
        blob = subprocess.check_output(['git', 'show', HEAD+':'+name], cwd=ROOT)
        check(hashlib.sha256(blob).hexdigest() == expected and sha(ROOT/name) == expected, 'Published/current implementation differs: '+name)
    result = rebind(raw, returned)
    candidates = []
    for path in (returned/'output/analysis').rglob('*.json'):
        candidate = read(path)
        if candidate.get('source_sha256') == SOURCE_SHA and candidate.get('canonical_path') and isinstance(candidate.get('stems'), list):
            if candidate.get('status') == 'complete' and candidate.get('supervision'):
                candidates.append((path, candidate))
    check(len(candidates) == 1, 'Expected exactly one complete supervised original separation receipt.')
    separation_path, separation_raw = candidates[0]
    separation = rebind(separation_raw, returned)
    check(Path(separation['source']) == SOURCE and sha(separation['canonical_path']) == separation['canonical_sha256'], 'Separation binding differs.')
    check({row['name'] for row in separation['stems']} == {'drums', 'bass', 'other', 'vocals'}, 'Four original stems required.')
    for row in separation['stems']:
        check(sha(row['path']) == row['sha256'], 'Stem hash differs: '+row['name'])
    for role, path in result['audio'].items():
        check(Path(path).is_file() and sha(path) == raw['output_sha256'][Path(path).name], 'Output hash differs: '+role)
    utility = ROOT/'.runtime/el-haraka-intro-20261014/delivery.py'
    spec = importlib.util.spec_from_file_location('existing_aaliyah_delivery_audit', utility)
    check(spec is not None and spec.loader is not None, 'Existing independent delivery utility unavailable.')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    audit, full, intro, canonical = module.independent_audit(result, separation)
    check(audit.get('technical_contract_passed') is True, 'Independent PCM audit failed: '+str(audit.get('reasons')))
    import soundfile as sf
    from djai.intro_preparation import _verify_canonical_source, audit_intro_handoff
    from djai.quality import loudness
    _verify_canonical_source(SOURCE, canonical, sf.info(canonical))
    handoff = audit_intro_handoff(full, result['cue_output_frame'])
    check(handoff.get('status') == 'passed_engineering_policy' and handoff['meter']['source_sha256'] == sha(full), 'Fresh handoff meter failed.')
    mp3_source = returned/'One In A Million - eight bar intro.mp3'
    export = read(returned/'MP3-EXPORT.json')
    check(export.get('status') == 'passed_engineering_policy' and export.get('professional_qualified') is False
          and sha(mp3_source) == export['sha256'] and sha(full) == export['source_wav_sha256'], 'Cloud MP3 export identity/status differs.')
    meter = loudness(mp3_source, sf.info(mp3_source).duration)
    check(meter.get('status') == 'measured' and math.isfinite(meter['true_peak_dbfs']) and meter['true_peak_dbfs'] <= -1.1,
          'Encoded MP3 peak policy failed.')
    check(meter['true_peak_dbfs'] == export['levels']['true_peak_dbfs'], 'Fresh encoded peak differs from cloud export.')
    construction = result['construction']
    phrase = construction['phrase_frames']
    offsets = construction['source_bar_offsets_frames']
    check(len(offsets) == 5 and offsets[0] == 0 and offsets[-1] == phrase
          and all(b > a for a, b in zip(offsets, offsets[1:])), 'Selected four-bar geometry invalid.')
    check(result['cue_output_frame'] == 2*phrase and raw['junction']['inserted_gap_frames'] == 0, 'Eight-bar endpoint or zero-gap contract failed.')
    intro_seconds = result['cue_output_frame']/result['sample_rate_hz']
    estimated_bpm = 32*60/intro_seconds
    delay = result['selection']['cue_selection']['onset_within_body_bar_frames']/result['sample_rate_hz']
    check(math.isfinite(delay), 'Vocal delay estimate invalid.')
    DEST.mkdir()
    mp3 = DEST/'One In A Million - eight bar intro.mp3'
    wav = DEST/'One In A Million - eight bar intro.wav'
    shutil.copyfile(mp3_source, mp3)
    shutil.copyfile(full, wav)
    check(sha(mp3) == export['sha256'] and sha(wav) == export['source_wav_sha256'], 'Delivered copy identity differs.')
    export.update(path=str(mp3), measured_encoded_file=meter,
                  verification_location='Fresh local measurement of cloud-encoded bytes; no local inference, rendering or encoding.')
    write(DEST/'mp3-export-receipt.json', export)
    write(DEST/'independent-audit.json', audit)
    write(DEST/'preparation-rebound.json', result)
    write(DEST/'separation-rebound.json', separation)
    evidence = {'status': 'complete', 'professional_qualified': False, 'published_source_commit': HEAD,
                'archive_sha256': sha(archive), 'verified_return_files': len(identities), 'source_sha256': SOURCE_SHA,
                'source_original_decode_verified': True, 'source_media_preserved': True, 'preparation': result,
                'independent_audit': audit, 'fresh_handoff': handoff, 'encoded_delivery': export,
                'raw_remote_receipts': str(returned), 'original_separation_receipt': str(separation_path),
                'limitations': ['Cue/grid and first lyric remain model estimates.', 'Engineering checks do not establish professional listening quality.',
                                'Vocal leakage, lead vocal semantics and effect taste remain unqualified.']}
    write(DEST/'delivery-evidence.json', evidence)
    page = module.render_page(DEST, wav, mp3, result, handoff, meter).replace('El Haraka de', 'One In A Million')
    note = ('<p><strong>8 bars / 32 beats / %.3f seconds.</strong> At the selected phrase\u2019s estimated %.2f BPM: '
            '8 \u00d7 4 \u00d7 60 / %.2f = %.3f seconds. The final-bar effect stays inside bar 8; the source song starts at bar 9. '
            'Estimated first lyric: %.3f seconds (%+.3f seconds relative to the eight-bar endpoint). These are model estimates.</p>') % (
                intro_seconds, estimated_bpm, estimated_bpm, intro_seconds, intro_seconds+delay, delay)
    page = page.replace('<h2>Measured levels and handoff</h2>', note+'<h2>Measured levels and handoff</h2>')
    with (DEST/'waveform.html').open('x', encoding='utf8', newline='\n') as stream:
        stream.write(page)
    check(sha(SOURCE) == SOURCE_SHA, 'Original source changed during delivery.')
    summary = {'status': 'passed_actual_audio_delivery_checks', 'checked_at': datetime.now(timezone.utc).isoformat(),
               'return_file_count': len(identities), 'source_implementation_modules': len(implementation), 'source_commit': HEAD,
               'source_original_decode_verified': True, 'body_pcm_identity': audit['evidence']['post_cue_float32_pcm_identity'],
               'repeat_pcm_identity': audit['evidence']['repeated_pre_effect_pcm_identity'], 'gap_frames': raw['junction']['inserted_gap_frames'],
               'fresh_handoff_status': handoff['status'], 'momentary_delta_lu': handoff['momentary_delta_lu'],
               'short_term_delta_lu': handoff['short_term_delta_lu'], 'encoded_lufs': meter['integrated_lufs'],
               'encoded_true_peak_dbtp': meter['true_peak_dbfs'], 'intro_bars': 8, 'intro_beats': 32,
               'intro_seconds': intro_seconds, 'estimated_phrase_bpm': estimated_bpm, 'first_lyric_delay_estimate_seconds': delay,
               'mp3': str(mp3), 'wav': str(wav), 'waveform': str(DEST/'waveform.html'), 'professional_qualified': False}
    write(RUN/'DELIVERY-CHECK.json', summary)
    print(json.dumps(summary, ensure_ascii=True, allow_nan=False))


if __name__ == '__main__':
    main()
