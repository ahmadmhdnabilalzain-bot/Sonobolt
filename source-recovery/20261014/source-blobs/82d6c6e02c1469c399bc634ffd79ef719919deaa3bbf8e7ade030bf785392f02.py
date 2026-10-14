"""Validate and publish two-root cloud returns; no inference/render/encoding.

Raw cloud receipts remain unchanged. Rebound views are derived records.
The candidate is an unpublished source freeze, never a claimed GitHub release.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
RUN = Path(__file__).resolve().parent
BASE = '0153f549fd9794feb34e17ad878e98252a030c6b'
CANDIDATE = '3843405d16badf710e067d742fc45bab6fa0cbf0'
PRIOR_ROOT = '/tmp/djai-aaliyah-intro-20261014'
CANDIDATE_ROOT = '/tmp/djai-intro-combined-candidate-20261014'
SOURCE = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/ytmp3free.cc_one-in-a-million-youtubemp3free.org.mp3')
SOURCE_SHA = '53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47'
sys.path.insert(0, str(ROOT/'src'))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    def pairs(rows):
        value = {}
        for key, item in rows:
            check(key not in value, 'Duplicate JSON key.')
            value[key] = item
        return value
    path = Path(path)
    check(path.stat().st_size <= 32*1024**2, 'Oversize JSON receipt.')
    value = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs,
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON.')))
    check(isinstance(value, dict), 'Receipt must be an object.')
    return value


def write(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write('\n')


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    check(spec is not None and spec.loader is not None, 'Verified helper cannot be imported.')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def extract_verified(archive, receipt_path, destination):
    receipt = read(receipt_path)
    check(receipt.get('status') == 'return_ready', 'Cloud return is not ready.')
    check(archive.stat().st_size == receipt['bytes'] and sha(archive) == receipt['sha256'], 'Return archive identity differs.')
    check(not destination.exists(), 'Return destination exists; preserving existing data.')
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        check(len(entries) <= 2000 and sum(entry.file_size for entry in entries) <= 1536*1024**2,
              'Archive population/expanded-size bound exceeded.')
        names = set()
        for entry in entries:
            path = PurePosixPath(entry.filename)
            check(not entry.is_dir() and not path.is_absolute() and entry.filename == path.as_posix()
                  and all(part not in ('', '.', '..') for part in path.parts), 'Unsafe archive member.')
            check('\\' not in entry.filename and ':' not in entry.filename
                  and not stat.S_ISLNK(entry.external_attr >> 16) and not entry.flag_bits & 1,
                  'Archive symlink, invalid path or encryption.')
            check(entry.file_size <= 150*1024**2 and entry.filename.casefold() not in names,
                  'Oversize or colliding archive destination.')
            names.add(entry.filename.casefold())
            check((destination/entry.filename).resolve().is_relative_to(destination.resolve()), 'Archive escape.')
        destination.mkdir()
        bundle.extractall(destination)
    identities = read(destination/'RETURN-HASHES.json')
    actual = {path.relative_to(destination).as_posix() for path in destination.rglob('*') if path.is_file()}-{'RETURN-HASHES.json'}
    check(set(identities) == actual and len(identities) == receipt['returned_files'], 'Returned file population differs.')
    check(all(sha(destination/name) == expected for name, expected in identities.items()), 'Returned file identity differs.')
    return identities


def main():
    global SOURCE
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--original-source', type=Path, default=SOURCE,
                        help='Same hash-bound recording at the verification host')
    parser.add_argument('--verification-host', choices=['local', 'cloud'], default='local')
    parser.add_argument('--returned', type=Path, default=RUN/'returned-candidate-v3')
    parser.add_argument('--destination', type=Path, default=ROOT/'demo-output/one-in-a-million-candidate-20261014')
    args = parser.parse_args()
    check((args.verification_host == 'cloud' and sys.platform == 'linux')
          or (args.verification_host == 'local' and sys.platform == 'win32'),
          'Verification host does not match the actual platform.')
    SOURCE = args.original_source.resolve(strict=True)
    returned, destination = args.returned.resolve(), args.destination.resolve()
    check(returned.is_relative_to(RUN) and destination.is_relative_to(ROOT/'demo-output')
          and not destination.exists(), 'Fresh owned return/delivery destinations required.')
    check(sha(SOURCE) == SOURCE_SHA, 'User original audio differs.')
    identities = extract_verified(args.archive, args.receipt, returned)
    prefixes = read(returned/'PATH-ASSOCIATIONS.json')
    check(prefixes == {PRIOR_ROOT: 'prior', CANDIDATE_ROOT: 'candidate'}, 'Unexpected two-root path associations.')
    def mapped(path):
        check(isinstance(path, str), 'Cloud file path must be a string.')
        for remote, prefix in prefixes.items():
            if path.startswith(remote+'/'):
                local = (returned/prefix/path[len(remote)+1:]).resolve()
                check(local.is_relative_to(returned/prefix) and local.is_file(), 'Missing/escaped mapped cloud file.')
                return local
        raise ValueError('File is outside the admitted original/candidate roots: '+path)
    def rebound(value):
        if isinstance(value, dict):
            return {rebound(key): rebound(item) for key, item in value.items()}
        if isinstance(value, list):
            return [rebound(item) for item in value]
        if isinstance(value, str):
            for remote, prefix in prefixes.items():
                if value.startswith(remote+'/'):
                    local = (returned/prefix/value[len(remote)+1:]).resolve()
                    check(local.is_relative_to(returned/prefix), 'Rebound view path escaped owned root.')
                    return str(local)
        return value
    freeze = read(returned/'candidate/SOURCE-FREEZE.json')
    check(freeze.get('status') == 'frozen_unpublished_candidate' and freeze.get('published') is False
          and freeze.get('base_commit') == BASE and freeze.get('candidate_commit') == CANDIDATE
          and freeze.get('candidate_repository') == CANDIDATE_ROOT and freeze.get('ci_qualified') is False
          and freeze.get('professional_qualified') is False, 'Unexpected/unqualified candidate source freeze.')
    files = freeze['source_files_sha256']
    base_names = {name for name in subprocess.check_output(
        ['git', 'ls-tree', '-r', '--name-only', BASE, 'src/djai'], cwd=ROOT, text=True).splitlines() if name.endswith('.py')}
    check(set(files) == base_names, 'Frozen source module population differs from reviewed base.')
    reviewed = ROOT/'.runtime/intro-corpus-20261014/combined-candidate-v3'
    for name, expected in files.items():
        check(sha(returned/'candidate'/name) == expected, 'Returned frozen candidate module differs: '+name)
        local = reviewed/name
        expected_reviewed = sha(local) if local.is_file() else hashlib.sha256(
            subprocess.check_output(['git', 'show', BASE+':'+name], cwd=ROOT)).hexdigest()
        check(expected == expected_reviewed, 'Frozen module differs from reviewed packet/base: '+name)
    raw = read(returned/'candidate/AALIYAH-CANDIDATE-RESULT.json')
    check(raw.get('status') == 'complete' and raw.get('preparation_status') == 'prepared_experimental'
          and raw.get('source_sha256') == SOURCE_SHA and raw.get('professional_qualified') is False,
          'Candidate render is refused, mismatched or incomplete.')
    expected_implementation = {CANDIDATE_ROOT+'/'+name: expected for name, expected in files.items()}
    check(raw.get('supervision', {}).get('implementation_hashes') == expected_implementation,
          'Render implementation differs from the actual frozen unpublished candidate.')
    check(read(mapped(raw['result_path'])) == raw, 'Copied top-level result differs from owned worker result.')
    job_root = mapped(raw['result_path']).parent
    status, request = read(job_root/'job-status.json'), read(job_root/'job.json')
    check(status.get('status') == 'complete' and status.get('cleanup_complete') is True
          and status.get('source_sha256') == SOURCE_SHA and request.get('source_sha256') == SOURCE_SHA
          and request.get('source') == PRIOR_ROOT+'/source.mp3'
          and raw['supervision'].get('cleanup_complete') is True
          and status.get('result_sha256') == sha(mapped(raw['result_path']))
          and status.get('request_sha256') == sha(job_root/'job.json')
          and raw['supervision'].get('request_sha256') == sha(job_root/'job.json')
          and all(request.get(key) == value for key, value in freeze['policies'].items()),
          'Render job/status/policy closure differs.')
    excluded_model_dependencies = {}
    for path, expected in raw['dependencies_sha256'].items():
        if path.startswith('/workspaces/djai-engine/models/'):
            excluded_model_dependencies[path] = expected
        else:
            check(sha(mapped(path)) == expected, 'Returned render dependency differs: '+path)
    prior_source = returned/'prior/source.mp3'
    check(sha(prior_source) == SOURCE_SHA, 'Returned original differs from user source.')
    separation_candidates = []
    for path in (returned/'prior/output/analysis').glob('*/separation.json'):
        row = read(path)
        if row.get('status') == 'complete' and row.get('source_sha256') == SOURCE_SHA:
            separation_candidates.append((path, row))
    check(len(separation_candidates) == 1, 'Exactly one original complete separation is required.')
    separation_path, separation_raw = separation_candidates[0]
    canonical = mapped(separation_raw['canonical_path'])
    check(sha(canonical) == separation_raw['canonical_sha256'], 'Canonical identity differs.')
    check({row['name'] for row in separation_raw['stems']} == {'drums', 'bass', 'other', 'vocals'}, 'Missing original stems.')
    for row in separation_raw['stems']:
        check(sha(mapped(row['path'])) == row['sha256'], 'Original stem identity differs.')
    full, intro = mapped(raw['audio']['full']), mapped(raw['audio']['intro'])
    for role, path in raw['audio'].items():
        check(sha(mapped(path)) == raw['output_sha256'][PurePosixPath(path).name], 'Saved output identity differs: '+role)
    uniform = raw.get('uniform_output_headroom', {})
    gain = raw['verification']['body_gain_linear']
    check(raw.get('headroom_policy') == 'uniform_output_gain'
          and uniform.get('status') == 'passed_complete_saved_output_peak_and_continuity'
          and type(gain) in (int, float) and math.isfinite(gain) and 0 < gain <= 1
          and uniform.get('applied_gain_linear') == gain and uniform.get('saved_output_sha256') == sha(full)
          and uniform.get('limiting_applied') is False and uniform.get('compression_applied') is False
          and abs(uniform['applied_gain_db']-20*math.log10(gain)) < 1e-7,
          'Declared whole-output constant gain is not bound to saved audio.')
    observer_path = returned/'candidate/independent_audit.py'
    check(sha(observer_path) == freeze['independent_audit_sha256']
          and sha(reviewed/'independent_audit.py') == freeze['independent_audit_sha256'],
          'Returned gain observer differs from the independently reviewed source.')
    observer = load_module('verified_candidate_gain_observer', observer_path)
    construction = raw['construction']
    fresh = observer.audit_intro(full, intro, canonical, raw['cue_source_frame'], construction['phrase_frames'],
                                 construction['final_bar_start_frame'], body_gain_linear=gain)
    cloud = read(returned/'candidate/AALIYAH-INDEPENDENT-AUDIT.json')
    check(fresh.get('technical_contract_passed') is True and cloud.get('technical_contract_passed') is True,
          'Independent gained-body audit failed.')
    for key in ('source_body_pcm_sha256', 'expected_gained_body_pcm_sha256', 'saved_body_pcm_sha256',
                'body_uniform_gain_equivalence', 'post_cue_float32_pcm_identity', 'repeated_pre_effect_pcm_identity'):
        check(fresh['evidence'][key] == cloud['evidence'][key], 'Fresh/cloud audit differs: '+key)
    check(fresh['evidence']['body_uniform_gain_equivalence'] is True
          and raw['verification']['body_uniform_gain_equivalence'] is True
          and raw['verification']['body_float32_pcm_identity'] == fresh['evidence']['post_cue_float32_pcm_identity'],
          'Uniform gain equivalence or honest original identity claim differs.')
    # These unchanged analysis modules are matched to frozen source before import.
    for name in ('audio.py', 'quality.py', 'cache.py'):
        check(sha(ROOT/'src/djai'/name) == files['src/djai/'+name], 'Local independent metering dependency differs.')
    import soundfile as sf
    from djai.intro_preparation import _verify_canonical_source, audit_intro_handoff
    from djai.quality import loudness
    _verify_canonical_source(SOURCE, canonical, sf.info(canonical))
    handoff = audit_intro_handoff(full, raw['cue_output_frame'])
    check(handoff.get('status') == 'passed_engineering_policy'
          and handoff['meter']['source_sha256'] == sha(full)
          and handoff['meter']['summary']['true_peak_dbfs'] <= -1.15, 'Fresh saved-WAV handoff/peak gate failed.')
    export = read(returned/'candidate/MP3-EXPORT.json')
    mp3_source = returned/'candidate/Aaliyah - One In A Million - eight bar intro.mp3'
    check(export.get('status') == 'passed_engineering_policy' and export.get('professional_qualified') is False
          and sha(mp3_source) == export['sha256'] and sha(full) == export['source_wav_sha256'], 'Cloud encoded export differs.')
    meter = loudness(mp3_source, sf.info(mp3_source).duration)
    check(meter.get('status') == 'measured' and math.isfinite(meter['true_peak_dbfs'])
          and meter['true_peak_dbfs'] <= -1.1
          and meter['true_peak_dbfs'] == export['levels']['true_peak_dbfs'], 'Fresh encoded peak gate differs.')
    phrase, offsets = construction['phrase_frames'], construction['source_bar_offsets_frames']
    meter_count = raw['selection']['beats_per_bar']
    check(type(meter_count) is int and 2 <= meter_count <= 7 and len(offsets) == 5
          and offsets[0] == 0 and offsets[-1] == phrase and all(a < b for a, b in zip(offsets, offsets[1:]))
          and raw['cue_output_frame'] == 2*phrase and raw['junction']['inserted_gap_frames'] == 0, 'Eight-bar geometry/gap contract failed.')
    destination.mkdir()
    mp3, wav = destination/'One In A Million - eight bar DJ intro.mp3', destination/'One In A Million - eight bar DJ intro.wav'
    shutil.copyfile(mp3_source, mp3)
    shutil.copyfile(full, wav)
    check(sha(mp3) == export['sha256'] and sha(wav) == export['source_wav_sha256'], 'Delivered copies differ.')
    result_view, separation_view = rebound(raw), rebound(separation_raw)
    write(destination/'preparation-rebound-view.json', result_view)
    write(destination/'separation-rebound-view.json', separation_view)
    write(destination/'independent-gain-audit.json', fresh)
    write(destination/'source-freeze.json', freeze)
    delivery_evidence = {
        'status': 'passed_delivery_engineering_checks', 'professional_qualified': False,
        'verification_host': args.verification_host,
        'source_implementation_status': 'frozen_unpublished_candidate', 'candidate_commit': CANDIDATE,
        'base_commit': BASE, 'github_publication_claimed': False, 'ci_qualified': False,
        'source_sha256': SOURCE_SHA, 'archive_sha256': sha(args.archive), 'returned_files': len(identities),
        'raw_receipts_preserved_at': str(returned), 'source_freeze_sha256': sha(returned/'candidate/SOURCE-FREEZE.json'),
        'cloud_model_dependencies_not_returned_or_locally_rehashed': excluded_model_dependencies,
        'original_body_pcm_identity': fresh['evidence']['post_cue_float32_pcm_identity'],
        'body_uniform_gain_equivalence': True, 'uniform_output_gain_linear': gain,
        'fresh_handoff': handoff, 'fresh_encoded_meter': meter,
        'audio': {'mp3': str(mp3), 'wav': str(wav)},
        'limitations': ['Unpublished code freeze is not green CI or release clearance.',
                       'Uniform attenuation is not original-body bit identity unless the independent comparison agrees.',
                       'Grid, pickup and first recognized vocal remain estimates; lead-vocal identity and professional taste are unqualified.']}
    utility = load_module('existing_candidate_waveform_utility', ROOT/'.runtime/el-haraka-intro-20261014/delivery.py')
    # Only the presentation copy uses post-attenuation reference measurements;
    # do not rewrite a raw source receipt or call gained samples unchanged.
    display = json.loads(json.dumps(result_view))
    display['construction']['level_matching']['matched_intro'] = uniform['gained_intro_phrase']
    display['construction']['level_matching']['source_reference'] = uniform['gained_reference']
    page = utility.render_page(destination, wav, mp3, display, handoff, meter)
    page = page.replace('El Haraka de', 'One In A Million').replace('eight-bar instrumental intro', 'eight-bar DJ intro')
    page = page.replace('The original decoded song body after the cue remains unchanged;',
                        'The original song timing is preserved with one declared constant gain applied to intro and body;')
    seconds = raw['cue_output_frame']/raw['sample_rate_hz']
    beats = 8*meter_count
    onset_offset = raw['selection']['cue_selection']['estimated_output_vocal_onset_relative_cue_frames']/raw['sample_rate_hz']
    note = ('<p><strong>8 bars / %d beats / %.3f seconds.</strong> Estimated phrase tempo %.2f BPM. '
            'Common output gain %.3f dB. Estimated first recognized vocal at %.3f seconds '
            '(%+.3f seconds relative to the intro endpoint); a negative offset is a preserved natural pickup. '
            'An instrumental bed with pickup does not claim absence of vocals throughout all eight bars.</p>') % (
                beats, seconds, beats*60/seconds, uniform['applied_gain_db'], seconds+onset_offset, onset_offset)
    page = page.replace('<h2>Measured levels and handoff</h2>', note+'<h2>Measured levels and handoff</h2>')
    with (destination/'waveform.html').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(page)
    check(sha(SOURCE) == SOURCE_SHA and sha(args.archive) == read(args.receipt)['sha256']
          and all(sha(returned/name) == expected for name, expected in identities.items()),
          'Original or raw return changed during publication.')
    write(destination/'delivery-evidence.json', delivery_evidence)
    print(json.dumps({'status': 'passed_delivery_engineering_checks', 'candidate_commit': CANDIDATE,
                      'github_publication_claimed': False, 'mp3': str(mp3), 'wav': str(wav),
                      'waveform': str(destination/'waveform.html'), 'intro_bars': 8, 'intro_beats': beats,
                      'uniform_output_gain_db': uniform['applied_gain_db'], 'professional_qualified': False}))


if __name__ == '__main__':
    main()
