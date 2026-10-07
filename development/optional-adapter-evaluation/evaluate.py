"""Guard-required execution of selected real offline automatic adapters.

This evaluation narrows model discovery by explicit profile. It retains actual
baseline, model workers, production gates, fusion and dependency-closure checks.
Its exit status establishes execution only, never music or singing accuracy.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import struct
import stat
import sys
import time
import uuid
import wave

from inventory import PROFILES, inspect, sha256

ROOT = Path(__file__).resolve().parents[2]
LIMITS = {'deadline_seconds': 600, 'process_tree_rss_mib': 3072,
          'minimum_launch_available_mib': 1536, 'available_floor_mib': 256}
PJS100 = {
    'relative_path': 'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav',
    'bytes': 1599172,
    'sha256': '55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa',
    'frames': 531692, 'sample_rate': 48000, 'channels': 1, 'sample_width_bytes': 3,
    'duration_seconds': 531692/48000,
    'edition': 'PJS corpus ver1.1', 'recording_group': 'pjs100',
    'license': 'CC BY-SA 4.0',
    'publisher': 'Junya Koguchi and Shinnosuke Takamichi',
    'publisher_url': 'https://sites.google.com/site/shinnosuketakamichi/research-topics/pjs_corpus',
    'reference_language': 'Japanese (ja); reference metadata only, not a decoder instruction',
    'reference_scope': [
        'Publisher source sentence is not independently audited performed orthographic truth.',
        'Publisher MusicXML/MIDI are composition references, not measured performed pitch/onsets.',
        'Separately released corrected labels are phoneme intervals, not word timing.',
        'Previously used development recording; model training overlap is unknown.',
        'One singer/song does not establish multilingual, Arabic or accompanied-music accuracy.'],
}


def verify_pjs100(source):
    """Bind unchanged original bytes and header; never supply reference text to ASR."""
    if source.is_symlink() or not source.is_file():
        raise RuntimeError('Original PJS100 recording unavailable or linked')
    if source.stat().st_size != PJS100['bytes'] or sha256(source) != PJS100['sha256']:
        raise RuntimeError('Original PJS100 recording size/SHA-256 differs')
    with wave.open(str(source), 'rb') as stream:
        geometry = (stream.getnframes(), stream.getframerate(), stream.getnchannels(),
                    stream.getsampwidth(), stream.getcomptype())
    if geometry != (PJS100['frames'], PJS100['sample_rate'], PJS100['channels'],
                    PJS100['sample_width_bytes'], 'NONE'):
        raise RuntimeError('Original PJS100 recording header differs')
    if source.stat().st_size != PJS100['bytes'] or sha256(source) != PJS100['sha256']:
        raise RuntimeError('Original PJS100 recording changed during preflight')


def save(path, value):
    staging = path.with_name(path.name+'.tmp')
    staging.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    staging.replace(path)


def frozen_code():
    return {str(path.resolve()): sha256(path) for path in
            [Path(__file__).resolve(), Path(__file__).with_name('inventory.py'),
             ROOT/'development/arabic-diagnostic-candidate/arabic_candidate.py',
             *sorted((ROOT/'src/djai').glob('*.py'))]}


def load_arabic_reference():
    """Load only the fixed reviewed reference/scoring helper; no runtime model."""
    path = ROOT/'development/arabic-diagnostic-candidate/arabic_candidate.py'
    spec = importlib.util.spec_from_file_location('_djai_fixed_arabic_reference', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _physical(path):
    path = Path(os.path.abspath(path))
    if path.resolve() != path:
        raise ValueError('Evaluation authority path is aliased.')
    for item in (path, *path.parents):
        details = item.lstat()
        if stat.S_ISLNK(details.st_mode) or getattr(details, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Evaluation authority path is linked.')
        if item == path and not stat.S_ISREG(details.st_mode):
            raise ValueError('Evaluation authority must be a regular file.')
        if item != path and not stat.S_ISDIR(details.st_mode):
            raise ValueError('Evaluation authority ancestor is not a directory.')
    return path


def _stamp(details):
    return (details.st_dev, details.st_ino, details.st_size,
            details.st_mtime_ns, details.st_ctime_ns)


def _identity(path, expected_sha256=None, expected_bytes=None):
    """Read exact original bytes without a callback or an unbounded buffer."""
    path = _physical(path)
    before = path.stat()
    if expected_bytes is not None and before.st_size != expected_bytes:
        raise ValueError('Evaluation authority byte count changed: '+str(path))
    digest, size = hashlib.sha256(), 0
    with path.open('rb') as stream:
        if _stamp(os.fstat(stream.fileno())) != _stamp(before):
            raise ValueError('Evaluation authority changed before its read.')
        for block in iter(lambda: stream.read(1024**2), b''):
            size += len(block)
            if size > before.st_size:
                raise ValueError('Evaluation authority grew during its bounded read.')
            digest.update(block)
        if _stamp(os.fstat(stream.fileno())) != _stamp(before):
            raise ValueError('Evaluation authority changed during its read.')
    if size != before.st_size or _stamp(_physical(path).stat()) != _stamp(before):
        raise ValueError('Evaluation authority physical identity changed.')
    observed = digest.hexdigest()
    if expected_sha256 is not None and observed != expected_sha256:
        raise ValueError('Evaluation authority SHA-256 changed: '+str(path))
    return {'path':str(path), 'bytes':size, 'sha256':observed}


def _read_bound_json(path, expected_sha256=None, expected_bytes=None):
    """Bind the parsed buffer itself to the original retained artifact hash."""
    path = _physical(path)
    limit = 16*1024**2
    if path.stat().st_size > limit:
        raise ValueError('Evaluation JSON exceeds its fixed read budget.')
    with path.open('rb') as stream:
        raw = stream.read(limit+1)
    if len(raw) > limit or (expected_bytes is not None and len(raw) != expected_bytes):
        raise ValueError('Evaluation JSON byte count differs.')
    observed = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and observed != expected_sha256:
        raise ValueError('Parsed evaluation JSON differs from the retained artifact identity.')
    def invalid(value):
        raise ValueError('Nonfinite evaluation JSON: '+value)
    value = json.loads(raw.decode('utf-8'), parse_constant=invalid)
    if not isinstance(value, dict):
        raise ValueError('Evaluation receipt must be a finite JSON object.')
    identity = _identity(path, observed, len(raw))
    return value, identity


def _save_bound(path, value):
    """Audit the actual writer against intended bytes, not a fresh identity."""
    raw = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False).encode('utf-8')
    expected = hashlib.sha256(raw).hexdigest()
    save(path, value)
    saved, identity = _read_bound_json(path, expected, len(raw))
    if saved != value:
        raise ValueError('Published evaluation document differs from the intended result.')
    return identity


def fixture(path):
    """Six seconds of deterministic tones/pulses; no human vocal recording."""
    rate = 16000
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((2, 2, rate, 0, 'NONE', 'not compressed'))
        for second in range(6):
            block = bytearray()
            for frame in range(second*rate, (second+1)*rate):
                t = frame/rate
                envelope = min(1., t/.05, (6-t)/.05)
                note = (220., 277.1826309769, 329.6275569129)[second % 3]
                signal = envelope*(.15*math.sin(2*math.pi*note*t)
                                     +.025*math.sin(2*math.pi*80*t)*math.exp(-(t % .5)*40))
                sample = round(max(-1., min(1., signal))*32767)
                block.extend(struct.pack('<hh', sample, sample))
            stream.writeframesraw(block)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--profile', choices=PROFILES, default='notes')
    parser.add_argument('--recording-profile', choices=('synthetic', 'pjs100', 'fleurs-ar-eg-0'), default='synthetic',
                        help='Owned recording choice; does not override production vocal/language gates')
    args = parser.parse_args()
    if not args.run:
        parser.error('Use --run only through scripts/run_guarded_check.py')
    if args.recording_profile == 'fleurs-ar-eg-0' and args.profile != 'notes-sound-lyrics':
        raise ValueError('The fixed Arabic diagnostic requires the existing notes-sound-lyrics profile.')
    # Verify actual enclosing supervisor ancestry before importing heavy runtimes.
    import psutil
    guarded = False
    for parent in psutil.Process().parents():
        try:
            command = parent.cmdline()
            guarded |= any(Path(part).name == 'run_guarded_check.py' for part in command)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    if not guarded:
        raise RuntimeError('Actual run_guarded_check.py ancestor is required')
    if psutil.virtual_memory().available < LIMITS['minimum_launch_available_mib']*1024**2:
        raise RuntimeError('Insufficient model-evaluation launch headroom')
    for name in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY', 'DO_NOT_TRACK'):
        os.environ[name] = '1'
    before = frozen_code()
    folder = ROOT/'benchmarks/optional-adapter-evaluation'/('evaluation-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    result = {'status': 'running', 'profile': args.profile, 'limits': LIMITS,
              'recording_profile': args.recording_profile,
              'synthetic_technical_execution_only': args.recording_profile == 'synthetic',
              'technical_execution_only': True, 'music_accuracy_measured': False,
              'full_music_understanding': False, 'network_acquisition_configured': False,
              'excluded_by_evaluation_scope': sorted(set(('dedicated_voice', 'sound_candidates', 'lyrics',
                  'stems', 'sections', 'pitch', 'notes'))-set(PROFILES[args.profile]))}
    save(folder/'results.json', result)
    try:
        authorities = {}
        def retain(identity):
            identity = dict(identity)
            previous = authorities.get(identity['path'])
            if previous is not None and previous != identity:
                raise ValueError('Contradictory original evaluation authority.')
            authorities[identity['path']] = identity
        for path, expected in before.items():
            retain(_identity(path, expected))
        assets = inspect(ROOT, args.profile, hash_assets=True)
        if not all(row['status'] == 'verified_bytes' for row in assets['assets']):
            raise RuntimeError('Required existing assets missing/invalid; no acquisition attempted')
        required = ['onnxruntime', 'soxr']
        if 'sound_candidates' in PROFILES[args.profile]:
            required += ['torch']
        if 'lyrics' in PROFILES[args.profile]:
            required += ['openai-whisper', 'tiktoken']
        if any(assets['packages'][name] is None for name in required):
            raise RuntimeError('Required package missing; no installation attempted')
        for row in assets['assets']:
            if 'manifest_sha256' in row:
                retain(_identity(ROOT/'models'/row['directory']/'manifest.json', row['manifest_sha256']))
            for asset in row.get('files', []):
                expected = asset.get('expected_sha256', asset.get('sha256'))
                if not isinstance(expected, str):
                    raise ValueError('Inspected model asset has no retained original identity.')
                retain(_identity(asset['path'], expected, asset['bytes']))
        arabic = None
        if args.recording_profile == 'fleurs-ar-eg-0':
            arabic = load_arabic_reference()
            recording = arabic.prepare_reference(ROOT)
            source = Path(recording['source']['path'])
            for authority in recording['files'].values():
                retain(_identity(authority['path'], authority['sha256'], authority['bytes']))
            fixture_description = 'Unchanged full FLEURS ar_eg read speech; reused development recording'
        elif args.recording_profile == 'pjs100':
            source = ROOT/PJS100['relative_path']
            verify_pjs100(source)
            recording = dict(PJS100, source_path=str(source.resolve()), changes='None; full original bytes',
                             source_interval_frames=[0, PJS100['frames']],
                             reference_review='development/optional-adapter-evaluation/REAL-LYRIC-REFERENCE.md',
                             reference_used_as_prompt=False, forced_language=None, vocal_gate_override=False)
            fixture_description = 'Unchanged full human singing recording PJS corpus ver1.1 pjs100'
        else:
            source = folder/'موسيقى اصطناعية.wav'
            fixture(source)
            recording = {'synthetic': True, 'human_vocal_recording': False,
                         'source_path': str(source.resolve()), 'reference_used_as_prompt': False,
                         'forced_language': None, 'vocal_gate_override': False}
            fixture_description = 'Six-second deterministic tone/pulse PCM16 stereo'
        source_sha = sha256(source)
        retain(_identity(source, source_sha))
        protocol = {'code': before, 'assets': assets, 'source_sha256': source_sha,
             'limits': LIMITS, 'profile': args.profile, 'recording_profile': args.recording_profile,
             'recording': recording, 'fixture': fixture_description,
             'success': 'Selected production adapters complete, saved map and closure verified; no general accuracy assertion'}
        protocol_identity = _save_bound(folder/'protocol.json', protocol)
        retain(protocol_identity)
        from djai.automatic_analysis import (LocalAdapters, SharedJobBudget, analyze_automatic,
                                             capture_dependency_closure, verify_dependency_closure)
        class EvaluationScope(LocalAdapters):
            def discover(self, branch):
                return super().discover(branch) if branch.name in PROFILES[args.profile] else None
        def guard():
            if time.monotonic()-started >= LIMITS['deadline_seconds']:
                raise RuntimeError('Evaluation deadline expired')
            if psutil.virtual_memory().available < LIMITS['available_floor_mib']*1024**2:
                raise RuntimeError('Evaluation reached available-memory floor')
        budget = SharedJobBudget(deadline_monotonic=started+600, supervisor_guard=guard)
        report = analyze_automatic(source, output_root=folder, budget=budget, remaining_tracks=0,
                                   adapters=EvaluationScope())
        closure = capture_dependency_closure(report, source_path=source, owned_root=folder)
        verify_dependency_closure(closure)
        for authority in closure['dependencies']:
            retain(_identity(authority['path'], authority['sha256'], authority['bytes']))
        rows = report['processing']['automatic_branches']
        selected = {row['name']: row for row in rows if row['name'] in PROFILES[args.profile]}
        result['selected_branch_status'] = {name: row['status'] for name, row in selected.items()}
        if set(selected) != set(PROFILES[args.profile]) or any(row['status'] != 'complete' for row in selected.values()):
            raise RuntimeError('Selected actual adapters did not all complete')
        if report['source']['sha256'] != source_sha or report['processing'].get('full_music_understanding') is not False:
            raise RuntimeError('Source or partial-understanding semantics differ')
        result['branches'] = rows
        if 'lyrics' in selected:
            artifact, artifact_identity = _read_bound_json(selected['lyrics']['result_path'],
                                                          selected['lyrics']['artifact_sha256'])
            retain(artifact_identity)
            result['lyric_window_statuses'] = [row['status'] for row in artifact['windows']]
            result['actual_whisper_decoding_attempted'] = any(row['status'] in
                ('transcribed_candidate', 'unintelligible_or_uncertain') for row in artifact['windows'])
            result['lyric_execution_scope'] = ('Normal production vocal gate admitted decoding; text accuracy unmeasured.'
                if result['actual_whisper_decoding_attempted'] else
                'Production gate retained abstention; selected adapter completion does not establish decoding coverage.')
            if arabic is not None:
                result['arabic_read_speech_diagnostic'] = arabic.score_lyrics(recording, artifact)
                result['lyric_execution_scope'] = (
                    'Accepted text scored against the retained publisher sentence for one reused read-speech recording; '
                    'no independent general accuracy, Arabic music or word-timing acceptance.'
                    if result['arabic_read_speech_diagnostic']['metrics'] is not None else
                    'Production abstention or rejected decoding retained; no accepted text and no fabricated score.')

        def audit_publication():
            # Observation callbacks precede the callback-free original-byte pass.
            guard()
            if frozen_code() != before or inspect(ROOT, args.profile, hash_assets=True) != assets:
                raise RuntimeError('Code or asset snapshot changed')
            if arabic is not None:
                arabic.verify_reference(recording)
            elif args.recording_profile == 'pjs100':
                verify_pjs100(source)
            verify_dependency_closure(closure)
            for authority in authorities.values():
                _identity(authority['path'], authority['sha256'], authority['bytes'])
            # Pure elapsed-time observation after all final reads, using the same
            # original deadline. No supervisor/model/writer callback follows it.
            if time.monotonic()-started >= LIMITS['deadline_seconds']:
                raise RuntimeError('Evaluation deadline expired during final publication')

        retain(_save_bound(folder/'dependency-closure.json', closure))
        audit_publication()
        result.update(status='complete_technical_execution_only', manifest=report['processing']['automatic_manifest_path'],
                      protocol_sha256=protocol_identity['sha256'], elapsed_seconds=time.monotonic()-started,
                      interpretation=('Single-recording development CER/WER is diagnostic only; training overlap is unknown. '
                          'Music and timing accuracy remain unmeasured; abstention is not vocal absence.'
                          if arabic is not None else
                          'Scores/note/text candidates remain unvalidated; skipped decoding is unknown, not vocal absence.'))
        retain(_save_bound(folder/'results.json', result))
        audit_publication()
    except BaseException as error:
        result.update(status='failed', error={'type': type(error).__name__, 'message': str(error)[:2000]},
                      elapsed_seconds=time.monotonic()-started)
        try:
            save(folder/'results.json', result)
        except BaseException as persistence_error:
            if hasattr(error, 'add_note'):
                error.add_note('Failed evaluation result could not be persisted: '+str(persistence_error)[:2000])
        raise
    print(folder/'results.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
