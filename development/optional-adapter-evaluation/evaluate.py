"""Guard-required execution of selected real offline automatic adapters.

This evaluation narrows model discovery by explicit profile. It retains actual
baseline, model workers, production gates, fusion and dependency-closure checks.
Its exit status establishes execution only, never music or singing accuracy.
"""
import argparse
import json
import math
import os
from pathlib import Path
import struct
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
             *sorted((ROOT/'src/djai').glob('*.py'))]}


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
    parser.add_argument('--recording-profile', choices=('synthetic', 'pjs100'), default='synthetic',
                        help='Owned recording choice; does not override production vocal/language gates')
    args = parser.parse_args()
    if not args.run:
        parser.error('Use --run only through scripts/run_guarded_check.py')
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
        if args.recording_profile == 'pjs100':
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
        save(folder/'protocol.json', {'code': before, 'assets': assets, 'source_sha256': source_sha,
             'limits': LIMITS, 'profile': args.profile, 'recording_profile': args.recording_profile,
             'recording': recording, 'fixture': fixture_description,
             'success': 'Selected production adapters complete, saved map and closure verified; no accuracy assertion'})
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
        rows = report['processing']['automatic_branches']
        selected = {row['name']: row for row in rows if row['name'] in PROFILES[args.profile]}
        result['selected_branch_status'] = {name: row['status'] for name, row in selected.items()}
        if set(selected) != set(PROFILES[args.profile]) or any(row['status'] != 'complete' for row in selected.values()):
            raise RuntimeError('Selected actual adapters did not all complete')
        if report['source']['sha256'] != source_sha or report['processing'].get('full_music_understanding') is not False:
            raise RuntimeError('Source or partial-understanding semantics differ')
        result['branches'] = rows
        if 'lyrics' in selected:
            artifact = json.loads(Path(selected['lyrics']['result_path']).read_text(encoding='utf-8'))
            result['lyric_window_statuses'] = [row['status'] for row in artifact['windows']]
            result['actual_whisper_decoding_attempted'] = any(row['status'] in
                ('transcribed_candidate', 'unintelligible_or_uncertain') for row in artifact['windows'])
            result['lyric_execution_scope'] = ('Normal production vocal gate admitted decoding; text accuracy unmeasured.'
                if result['actual_whisper_decoding_attempted'] else
                'Production gate retained abstention; selected adapter completion does not establish decoding coverage.')
        if args.recording_profile == 'pjs100':
            verify_pjs100(source)
        if frozen_code() != before or inspect(ROOT, args.profile, hash_assets=True) != assets or sha256(source) != source_sha:
            raise RuntimeError('Code, source or asset snapshot changed')
        guard()
        verify_dependency_closure(closure)
        save(folder/'dependency-closure.json', closure)
        result.update(status='complete_technical_execution_only', manifest=report['processing']['automatic_manifest_path'],
                      protocol_sha256=sha256(folder/'protocol.json'), elapsed_seconds=time.monotonic()-started,
                      interpretation='Scores/note/text candidates remain unvalidated; skipped decoding is unknown, not vocal absence.')
    except BaseException as error:
        result.update(status='failed', error={'type': type(error).__name__, 'message': str(error)[:2000]},
                      elapsed_seconds=time.monotonic()-started)
        save(folder/'results.json', result)
        raise
    save(folder/'results.json', result)
    print(folder/'results.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
