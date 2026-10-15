"""Local command line; no audio uploads, API keys, or remote inference."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import webbrowser
import uuid
import time

from . import __version__
from .audio import AudioError, ROOT, executable


def _mix_duration(value: str) -> float:
    try:
        duration = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Duration must be positive finite seconds.') from exc
    if not math.isfinite(duration) or duration <= 0:
        raise argparse.ArgumentTypeError('Duration must be positive finite seconds.')
    return duration


def _mix_audio_path(value: str) -> Path:
    if '://' in value or value.startswith(('\\\\', '//')):
        raise argparse.ArgumentTypeError('Supply a local audio filesystem path, not a URL or network share.')
    return Path(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='DJAI — local music-understanding baseline')
    parser.add_argument('--version', action='version', version=__version__)
    commands = parser.add_subparsers(dest='command', required=True)
    create_mix_parser = commands.add_parser(
        'create-mix', help='Automatically plan and render a bounded local mix from files and total duration')
    create_mix_parser.add_argument('audio', nargs='+', type=_mix_audio_path,
                                   help='2-20 local audio files; order and passages are selected automatically')
    create_mix_parser.add_argument('--duration', required=True, type=_mix_duration,
                                   help='Requested total playback duration in seconds')
    create_mix_parser.add_argument('--instructions',
                                   help='Optional musical instructions; unsupported requests return a recorded result')
    create_mix_parser.add_argument('--output', type=Path, default=ROOT/'outputs')
    intro_parser = commands.add_parser('prepare-intro', help='Prepare eight estimated instrumental bars with an aligned original-song handoff')
    intro_parser.add_argument('audio', type=Path)
    intro_parser.add_argument('--separation', type=Path, help='Reuse a source-bound aligned separation.json')
    intro_parser.add_argument('--grid', type=Path, help='Reuse a source-bound estimated beat/downbeat grid')
    intro_parser.add_argument('--vocal-evidence', type=Path, help='Reuse source-bound corroborated singing and word timing')
    intro_parser.add_argument('--language', help='Optional installed transcription-model language code')
    intro_parser.add_argument('--headroom-policy', choices=['final_peak_minus3_v1', 'preserve_source_pcm', 'uniform_output_gain'],
                              default='final_peak_minus3_v1',
                              help='Default final -3 dB peak ceiling uses one nonboosting gain; explicit old policies support historical replay')
    intro_parser.add_argument('--export-mp3', action='store_true',
                              help='Also publish a separately peak-verified MP3 under the final peak policy')
    intro_parser.add_argument('--vocal-anchor-policy',
                              choices=['corroborated_word_timestamp', 'acoustic_phrase_start_v1', 'acoustic_phrase_start_v2', 'first_sustained_phrase_v1', 'first_sustained_context_v1'],
                              default='corroborated_word_timestamp',
                              help='V1 protects the first word; V2 selects earliest voice. first_sustained_phrase_v1 requires its separate cue policy and audits omitted prefix voice; first_sustained_context_v1 additionally audits one source-derived ASR window at the active cut; none certifies lead or first phonation')
    intro_parser.add_argument('--vocal-pickup-policy',
                              choices=['preserve_bounded_pickup', 'containing_bar', 'preserve_half_beat_pickup'],
                              default='preserve_bounded_pickup',
                              help='Explicit optional half-local-beat pickup remains an experimental arrangement policy')
    intro_parser.add_argument('--cue-policy', choices=['first_vocal', 'opening', 'first_sustained_phrase'], default='first_vocal',
                              help='First vocal by default; first_sustained_phrase is an explicit 3s/8s grouping arrangement hypothesis, not first phonation')
    intro_parser.add_argument('--output', type=Path, default=ROOT/'outputs')
    voice_parser = commands.add_parser('voice-activity', help='Experimental dedicated voice scores; not verified instrument/voice labels')
    voice_parser.add_argument('audio', type=Path)
    voice_parser.add_argument('--output', type=Path, default=ROOT/'outputs')
    voice_parser.add_argument('--timeout-seconds', type=float, default=600)
    similarity_parser=commands.add_parser('audio-text-similarity',help='Compare a ten-second excerpt with explicit text prompts; similarities are not verified labels')
    similarity_parser.add_argument('audio',type=Path)
    similarity_parser.add_argument('--prompt',action='append',required=True,help='Comparison text; repeat for each prompt (maximum 32)')
    similarity_parser.add_argument('--start-seconds',type=float,default=0.)
    similarity_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    similarity_parser.add_argument('--timeout-seconds',type=float,default=600.)
    instrument_parser=commands.add_parser('instrument-profile',help='Apply an explicit experimental instrument profile to saved ten-second Cnn6 evidence')
    instrument_parser.add_argument('evidence',type=Path,help='Existing sound-evidence.json; no new inference')
    instrument_parser.add_argument('--profile',type=Path,default=ROOT/'profiles/openmic20-experimental.json')
    instrument_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    loops_parser=commands.add_parser('loop-regions',help='Measure pulse-bounded loop candidates against an existing music map')
    loops_parser.add_argument('audio',type=Path)
    loops_parser.add_argument('report',type=Path)
    loops_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    bass_pitch_parser=commands.add_parser('bass-pitch',help='Track low periodic pitch on an existing verified estimated bass stem')
    bass_pitch_parser.add_argument('separation',type=Path)
    bass_pitch_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    bass_pitch_parser.add_argument('--timeout-seconds',type=float,default=1800)
    activity_parser=commands.add_parser('source-activity',help='Measure aligned separated-stem levels without inferring musical roles')
    activity_parser.add_argument('separation',type=Path)
    activity_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    notes_parser=commands.add_parser('polyphonic-notes',help='Estimate overlapping notes using an explicitly installed local model')
    notes_parser.add_argument('audio',type=Path)
    notes_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    notes_parser.add_argument('--timeout-seconds',type=float,default=1800)
    pitch_parser=commands.add_parser('pitch-track',help='Resource-controlled monophonic pitch experiment with explicit unpitched frames')
    pitch_parser.add_argument('audio',type=Path)
    pitch_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    pitch_parser.add_argument('--profile',choices=['general','low-bass'],default='general')
    pitch_parser.add_argument('--method',choices=['yin','pyin'],default='pyin')
    pitch_parser.add_argument('--timeout-seconds',type=float,default=1800)
    structure_parser = commands.add_parser('structure', help='Estimate semantic sections using local stems and a trained model')
    structure_parser.add_argument('audio', type=Path)
    structure_parser.add_argument('--output', type=Path, default=ROOT/'outputs')
    structure_parser.add_argument('--separation', type=Path, help='Reuse an existing verified separation.json')
    structure_parser.add_argument('--timeout-seconds', type=float, default=1800)
    structure_parser.add_argument('--window-seconds',type=float,default=180,help='Maximum model context, 30-180 seconds; smaller windows reduce memory and change predictions')
    structure_parser.add_argument('--model', choices=['fold0','ensemble'], default='fold0')
    set_plan = commands.add_parser('render-set-plan', help='Execute explicit ordered passages at an exact total duration')
    set_plan.add_argument('manifest', type=Path)
    set_plan.add_argument('--output', type=Path, default=ROOT/'outputs')
    candidate = commands.add_parser('pulse-transition', help='Experimental automatic pulse-aligned overlap; abstains on drift')
    candidate.add_argument('first', type=Path)
    candidate.add_argument('second', type=Path)
    candidate.add_argument('--output', type=Path, default=ROOT/'outputs')
    candidate.add_argument('--pulses', type=int, default=16)
    search_parser=commands.add_parser('search-transitions',help='Compare bounded pulse plans from two saved music maps without rendering')
    search_parser.add_argument('first_report',type=Path)
    search_parser.add_argument('second_report',type=Path)
    search_parser.add_argument('--pulses',type=int,default=16)
    search_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    alternatives_parser=commands.add_parser('render-transition-candidates',help='Render and technically audit up to three short pulse alternatives from saved music maps')
    alternatives_parser.add_argument('first_report',type=Path)
    alternatives_parser.add_argument('second_report',type=Path)
    alternatives_parser.add_argument('--pulses',type=int,default=8)
    alternatives_parser.add_argument('--count',type=int,default=3)
    alternatives_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    compare = commands.add_parser('compare-passages', help='Compare region-specific evidence from two analysis JSON files')
    compare.add_argument('first_report', type=Path)
    compare.add_argument('second_report', type=Path)
    compare.add_argument('--first-start', type=float, required=True)
    compare.add_argument('--first-end', type=float, required=True)
    compare.add_argument('--second-start', type=float, required=True)
    compare.add_argument('--second-end', type=float, required=True)
    render = commands.add_parser('transition', help='Render explicit two-deck passages with overlap and bass exchange')
    render.add_argument('first', type=Path)
    render.add_argument('second', type=Path)
    render.add_argument('--output', type=Path, default=ROOT/'outputs')
    render.add_argument('--first-start', type=float, default=0.)
    render.add_argument('--second-start', type=float, default=0.)
    render.add_argument('--first-duration', type=float, default=30.)
    render.add_argument('--second-duration', type=float, default=30.)
    render.add_argument('--second-tempo', type=float, default=1.)
    render.add_argument('--overlap', type=float, default=8.)
    render.add_argument('--outgoing-filter',choices=['lowpass','highpass'])
    render.add_argument('--filter-start-hz',type=float,default=80.)
    render.add_argument('--filter-end-hz',type=float,default=8000.)
    analyze_parser = commands.add_parser('analyze', help='Analyze one local recording')
    analyze_parser.add_argument('audio', type=Path)
    analyze_parser.add_argument('--output', type=Path, default=ROOT / 'outputs')
    analyze_parser.add_argument('--open', action='store_true', help='Open the local HTML timeline')
    analyze_parser.add_argument('--rhythm-method', choices=['auto', 'baseline', 'beat-this'], default='auto')
    analyze_parser.add_argument('--no-cache', action='store_true')
    analyze_parser.add_argument('--sound-model',choices=['cnn6','cnn14'],default='cnn6',help='Optional classifier used with --sound-tags')
    analyze_parser.add_argument('--sound-window-seconds',type=int,choices=[2,10],default=2,help='Sound-classifier context used with --sound-tags; longer windows blur activity timing')
    analyze_parser.add_argument('--sound-tags', action='store_true', help='Include provisional local vocal/instrument evidence')
    analyze_parser.add_argument('--voice-activity', action='store_true', help='Include separate experimental dedicated voice scores; does not change lyric gating')
    analyze_parser.add_argument('--pitch', action='store_true', help='Include monophonic YIN pitch candidates; mixtures can fail')
    analyze_parser.add_argument('--semantic-structure', action='store_true', help='Include trained section candidates with bounded long-track windows')
    analyze_parser.add_argument('--structure-model', choices=['fold0','ensemble'], default='fold0')
    analyze_parser.add_argument('--detailed-pitch',action='store_true',help='Attach bounded pYIN periodic-pitch trajectory')
    analyze_parser.add_argument('--notes',action='store_true',help='Attach experimental overlapping note candidates from installed Basic Pitch')
    analyze_parser.add_argument('--loop-regions',action='store_true',help='Measure pulse-bounded loop seams and available word/note crossings')
    analyze_parser.add_argument('--lyrics', action='store_true', help='Include bounded multilingual transcription')
    analyze_parser.add_argument('--bass-pitch',action='store_true',help='Attach low-bass pitch from an aligned estimated stem')
    analyze_parser.add_argument('--source-activity',action='store_true',help='Measure broad stem activity, reusing or creating aligned separation')
    analyze_parser.add_argument('--stems', action='store_true', help='Create and attach aligned broad source stems')
    analyze_parser.add_argument('--lyric-model', choices=['base','small-int8','turbo-int8'],default='base')
    demo_parser = commands.add_parser('demo', help='Analyze a generated 120 BPM synthetic example')
    demo_parser.add_argument('--open', action='store_true')
    commands.add_parser('doctor', help='Check the local runtime without downloading anything')
    commands.add_parser('install-model', help='Explicitly download the local CPU beat model')
    commands.add_parser('install-stem-model', help='Explicitly download the broad separation model')
    refinement_install = commands.add_parser('install-drum-refinement-model', help='Explicitly install the paired five-head drum assets; MDX package must already be installed')
    refinement_install.add_argument('--model-root', type=Path)
    refinement = commands.add_parser('refine-stems', help='Refine admitted saved SW-six stems into five raw groups in one bounded worker')
    refinement.add_argument('canonical_input', type=_mix_audio_path)
    refinement.add_argument('--raw-seal', type=Path, required=True)
    refinement.add_argument('--raw-directory', type=Path, required=True)
    refinement.add_argument('--model-root', type=Path)
    refinement.add_argument('--output', type=Path, required=True)
    refinement.add_argument('--timeout-seconds', type=float, default=600)
    refinement.add_argument('--memory-mib', type=int, default=3072)
    commands.add_parser('install-sound-model-cnn14',help='Explicitly acquire the larger optional PANNs classifier')
    commands.add_parser('install-sound-model', help='Explicitly download the small vocal/instrument evidence model')
    commands.add_parser('install-lyric-model', help='Explicitly download multilingual Whisper base')
    commands.add_parser('install-small-lyric-model', help='Download pinned Whisper small for CPU INT8 inference')
    commands.add_parser('install-turbo-lyric-model',help='Explicitly acquire the pinned optional turbo transcription model')
    commands.add_parser('install-turbo-int8-model',help='Explicitly acquire the separate prequantized turbo checkpoint')
    turbo_parser=commands.add_parser('turbo-probe',help='Bounded forced-decoding resource experiment; not the production lyric pipeline')
    turbo_parser.add_argument('audio',type=Path)
    turbo_parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    turbo_parser.add_argument('--checkpoint-profile',choices=['published-fp16','prequantized-int8'],default='published-fp16')
    commands.add_parser('install-structure-model', help='Explicitly acquire publisher-verified single-fold semantic structure model')
    commands.add_parser('install-basic-pitch',help='Explicitly install the small pinned ONNX note model')
    commands.add_parser('install-htdemucs',help='Explicitly install the original verified HTDemucs separator')
    commands.add_parser('install-structure-ensemble', help='Explicitly acquire all eight publisher Harmonix folds')
    lyrics = commands.add_parser('transcribe', help='Estimate original-script lyrics/speech locally')
    lyrics.add_argument('audio', type=Path)
    lyrics.add_argument('--output', type=Path, default=ROOT/'outputs')
    lyrics.add_argument('--language', help='Optional supported language code; otherwise detected per window')
    lyrics.add_argument('--timeout-seconds', type=float, default=1800)
    lyrics.add_argument('--lyric-model', choices=['base','small-int8','turbo-int8'],default='base')
    stems = commands.add_parser('separate', help='Create aligned broad stems in a bounded local worker')
    stems.add_argument('audio', type=Path)
    stems.add_argument('--output', type=Path, default=ROOT/'outputs')
    stems.add_argument('--model',choices=['hdemucs','htdemucs'],default='hdemucs')
    stems.add_argument('--segment-seconds', type=float, default=2)
    stems.add_argument('--timeout-seconds', type=float, default=1800)
    stems.add_argument('--memory-mib', type=int, default=3072)
    batch = commands.add_parser('batch', help='Analyze a folder sequentially; reruns reuse validated cached work')
    batch.add_argument('source', type=Path)
    batch.add_argument('--output', type=Path, required=True)
    batch.add_argument('--rhythm-method', choices=['auto', 'baseline', 'beat-this'], default='auto')
    fixture = commands.add_parser('benchmark-fixture', help='Generate synthetic regression references')
    fixture.add_argument('destination', type=Path)
    evaluation = commands.add_parser('evaluate', help='Score analysis against independent event references')
    evaluation.add_argument('manifest', type=Path)
    evaluation.add_argument('--split', choices=['development', 'calibration', 'test'], default='development')
    evaluation.add_argument('--rhythm-method', choices=['baseline', 'beat-this', 'auto'], default='baseline')
    evaluation.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == 'create-mix' and not 2 <= len(args.audio) <= 20:
        create_mix_parser.error('Supply 2-20 local audio files.')
    try:
        if args.command == 'create-mix':
            from .mix_controller import run_supervised_mix
            # JSON may contain Arabic paths/instructions on a Windows console
            # whose initial encoding cannot represent them. Capture streams
            # such as StringIO already support Unicode and need no reconfigure.
            reconfigure = getattr(sys.stdout, 'reconfigure', None)
            if callable(reconfigure):
                reconfigure(encoding='utf-8')
            result = run_supervised_mix(args.audio, duration_seconds=args.duration, instructions=args.instructions,
                                        output_root=args.output)
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
            return 0 if result['status'] == 'complete' else 2
        if args.command == 'prepare-intro':
            from .intro_preparation import prepare_intro
            anchor_options = ({'vocal_anchor_policy': args.vocal_anchor_policy}
                              if args.vocal_anchor_policy != 'corroborated_word_timestamp' else {})
            result = prepare_intro(args.audio, args.output, separation_path=args.separation,
                                   grid_path=args.grid, vocal_evidence_path=args.vocal_evidence,
                                   language=args.language, cue_policy=args.cue_policy,
                                   vocal_pickup_policy=args.vocal_pickup_policy,
                                   headroom_policy=args.headroom_policy, export_mp3=args.export_mp3, **anchor_options)
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
            return 0 if result.get('preparation_status') == 'prepared_experimental' else 2
        if args.command == 'voice-activity':
            from .jobs import run_worker
            result = run_worker(args.audio, args.output, module='djai.veracity_activity_worker',
                                result_name='voice-activity.json', parameters={},
                                timeout_seconds=args.timeout_seconds, memory_mib=3072)
            print(json.dumps({key: result[key] for key in
                              ('result_path', 'status', 'evidence_kind', 'frame_count',
                               'smoothed_max', 'author_threshold_pass_frames', 'resources', 'limitations')},
                             indent=2, ensure_ascii=False))
            return 0
        if args.command == 'audio-text-similarity':
            from .audio_text_similarity import validate_prompts
            from .jobs import run_worker
            prompts=validate_prompts(args.prompt)
            result=run_worker(args.audio,args.output,module='djai.clap_worker',result_name='similarity.json',
                              parameters={'prompts':prompts,'start_seconds':args.start_seconds},timeout_seconds=args.timeout_seconds,memory_mib=3072)
            print(json.dumps({'result_path':result['result_path'],'similarities':result['similarities'],
                              'resources':result['resources'],'limits':result['limits']},indent=2,ensure_ascii=False))
            return 0
        if args.command == 'instrument-profile':
            from .instrument_profile import apply_instrument_profile
            from .cache import file_hash,atomic_json
            for path in (args.evidence,args.profile):
                if path.stat().st_size>32*1024*1024:
                    raise ValueError('Instrument profile inputs exceed the 32 MiB file limit.')
            identities={str(p.resolve()):file_hash(p) for p in (args.evidence,args.profile)}
            evidence=json.loads(args.evidence.read_text(encoding='utf-8'))
            profile=json.loads(args.profile.read_text(encoding='utf-8'))
            result=apply_instrument_profile(evidence,profile)
            if any(file_hash(Path(path))!=digest for path,digest in identities.items()):
                raise ValueError('Instrument profile inputs changed during application.')
            result['input_artifact_sha256']=identities
            destination=args.output.resolve()/('instrument-profile-'+uuid.uuid4().hex)
            destination.mkdir(parents=True,exist_ok=False)
            atomic_json(destination/'instrument-profile.json',result)
            print(json.dumps({'result_path':str(destination/'instrument-profile.json'),'status':result['status']},indent=2))
            return 0
        if args.command == 'install-basic-pitch':
            from .basic_pitch_model import install_basic_pitch
            print(json.dumps(install_basic_pitch(),indent=2))
            return 0
        if args.command == 'polyphonic-notes':
            from .jobs import run_worker
            result=run_worker(args.audio,args.output,module='djai.basic_pitch_worker',result_name='polyphonic-notes.json',
                              parameters={},timeout_seconds=args.timeout_seconds)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return 0
        if args.command == 'pitch-track':
            from .jobs import run_worker
            result=run_worker(args.audio,args.output,module='djai.pitch_worker',result_name='pitch.json',
                              parameters={'method':args.method,'profile':args.profile},timeout_seconds=args.timeout_seconds)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return 0
        if args.command == 'install-htdemucs':
            from .htdemucs_model import install_htdemucs
            print(json.dumps(install_htdemucs(),indent=2))
            return 0
        if args.command == 'install-structure-ensemble':
            from .structure_model import install_structure_ensemble
            print(json.dumps(install_structure_ensemble(),indent=2))
            return 0
        if args.command == 'structure':
            from .structure import analyze_structure
            print(json.dumps(analyze_structure(args.audio,args.output,separation_path=args.separation,
                                              timeout_seconds=args.timeout_seconds,model=args.model,window_seconds=args.window_seconds),ensure_ascii=False,indent=2))
            return 0
        if args.command == 'install-structure-model':
            from .structure_model import install_structure_model
            print(json.dumps(install_structure_model(),indent=2))
            return 0
        if args.command == 'render-set-plan':
            from .set_render import render_set_plan
            manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
            result = render_set_plan(manifest,args.output)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return 0
        if args.command == 'pulse-transition':
            from .candidates import render_pulse_candidate
            result = render_pulse_candidate(args.first,args.second,args.output,pulse_count=args.pulses)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return 0
        if args.command == 'compare-passages':
            from .passages import compare_passages
            from .contracts import validate_report
            first = json.loads(args.first_report.read_text(encoding='utf-8'))
            second = json.loads(args.second_report.read_text(encoding='utf-8'))
            validate_report(first)
            validate_report(second)
            print(json.dumps(compare_passages(first, second, first_start=args.first_start,first_end=args.first_end,
                                              second_start=args.second_start,second_end=args.second_end),indent=2))
            return 0
        if args.command == 'transition':
            from .transition import transition
            result = transition(args.first,args.second,args.output,first_start=args.first_start,
                                second_start=args.second_start,first_duration=args.first_duration,
                                second_duration=args.second_duration,second_tempo=args.second_tempo,overlap=args.overlap,
                                outgoing_filter={'mode':args.outgoing_filter,'start_hz':args.filter_start_hz,'end_hz':args.filter_end_hz} if args.outgoing_filter else None)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return 0
        if args.command=='install-small-lyric-model':
            from .fast_lyric_model import install_fast_model
            print(json.dumps(install_fast_model(),indent=2))
            return 0
        if args.command == 'install-lyric-model':
            from .lyric_model import install_lyric_model
            print(json.dumps(install_lyric_model(), indent=2))
            return 0
        if args.command == 'transcribe':
            from .lyrics import transcribe
            result = transcribe(args.audio,args.output,language=args.language,timeout_seconds=args.timeout_seconds,backend=args.lyric_model)
            print(json.dumps({'result_path': result['result_path'], 'resources': result['resources'],
                              'windows': result['windows']},ensure_ascii=False,indent=2))
            return 0
        if args.command == 'install-sound-model-cnn14':
            from .tag_model_cnn14 import install_tag_model_cnn14
            print(json.dumps(install_tag_model_cnn14(),indent=2))
            return 0
        if args.command == 'install-sound-model':
            from .tag_model import install_tag_model
            print(json.dumps(install_tag_model(), indent=2))
            return 0
        if args.command == 'install-stem-model':
            from .stem_model import install_stem_model
            print(json.dumps(install_stem_model(), indent=2))
            return 0
        if args.command == 'install-drum-refinement-model':
            from .drum_refinement_model import install_drum_refinement_model
            print(json.dumps(install_drum_refinement_model(args.model_root), indent=2))
            return 0
        if args.command == 'refine-stems':
            from .drum_refinement import refine_stems
            result = refine_stems(args.canonical_input, args.raw_seal, args.raw_directory, args.output,
                                  model_root=args.model_root, timeout_seconds=args.timeout_seconds,
                                  memory_mib=args.memory_mib)
            print(json.dumps(result, indent=2))
            return 0
        if args.command == 'separate':
            from .separation import separate
            result = separate(args.audio, args.output, segment_seconds=args.segment_seconds,
                              timeout_seconds=args.timeout_seconds, memory_mib=args.memory_mib, model=args.model)
            print(json.dumps(result, indent=2))
            return 0
        if args.command == 'batch':
            from .batch import analyze_folder
            result = analyze_folder(args.source.resolve(), args.output.resolve(), rhythm_method=args.rhythm_method)
            print(json.dumps(result, indent=2))
            return 0 if result['status'] == 'complete' else 2
        if args.command == 'install-model':
            from .models import install_model
            print(install_model())
            return 0
        if args.command == 'benchmark-fixture':
            from .evaluation import make_benchmark
            print(make_benchmark(args.destination.resolve()))
            return 0
        if args.command == 'evaluate':
            from .evaluation import evaluate
            from .cache import atomic_json
            if args.output.exists():
                raise ValueError('Evaluation output already exists; choose a new filename.')
            result = evaluate(args.manifest.resolve(), split=args.split, rhythm_method=args.rhythm_method)
            atomic_json(args.output.resolve(), result)
            print(json.dumps(result['summary'], indent=2))
            print(f"Failed items: {result['failed_items']} | {args.output.resolve()}")
            return 2 if result['failed_items'] else 0
        if args.command == 'loop-regions':
            from .loop_regions import analyze_loop_regions
            from .cache import atomic_json
            from .contracts import validate_report
            report=json.loads(args.report.read_text(encoding='utf-8-sig'))
            # This command recomputes the branch, including reports with older
            # loop policies. Validate its current inputs without stale output.
            report['analysis'].pop('loop_regions',None)
            report['evidence']=[row for row in report.get('evidence',[]) if row['capability']!='loop_regions']
            validate_report(report)
            result=analyze_loop_regions(args.audio,report)
            destination=args.output.resolve()/('loop-regions-'+uuid.uuid4().hex)
            destination.mkdir(parents=True,exist_ok=False)
            atomic_json(destination/'loop-regions.json',result)
            print(json.dumps({'result_path':str(destination/'loop-regions.json'),'candidates':len(result['candidates'])},indent=2))
            return 0
        if args.command=='install-turbo-lyric-model':
            from .turbo_lyric_model import install_turbo_model
            print(json.dumps(install_turbo_model(),indent=2))
            return 0
        if args.command=='install-turbo-int8-model':
            from .turbo_int8_model import install_turbo_int8_model
            print(json.dumps(install_turbo_int8_model(),indent=2))
            return 0
        if args.command=='turbo-probe':
            from .jobs import run_worker
            result=run_worker(args.audio,args.output,module='djai.turbo_probe_worker',result_name='turbo-probe.json',
                              parameters={'checkpoint_profile':args.checkpoint_profile},timeout_seconds=600,memory_mib=3072)
            print(json.dumps({'result_path':result['result_path'],'status':result['status'],'resources':result['resources']},indent=2))
            return 0
        if args.command in ('search-transitions','render-transition-candidates'):
            import uuid
            from .candidates import search_pulse_candidates
            from .contracts import validate_report
            from .cache import file_hash,atomic_json
            reports=[];identities=[]
            for path in (args.first_report,args.second_report):
                if path.stat().st_size>32*1024**2:raise ValueError('Saved music map exceeds32MiB.')
                identities.append(file_hash(path))
                report=json.loads(path.read_text(encoding='utf-8'))
                validate_report(report);reports.append(report)
            if args.command=='render-transition-candidates':
                from .candidates import render_pulse_alternatives
                if identities!=[file_hash(p) for p in (args.first_report,args.second_report)]:
                    raise ValueError('Saved music maps changed while loading.')
                result=render_pulse_alternatives(*reports,args.output,pulse_count=args.pulses,max_candidates=args.count)
                result['input_artifact_sha256']=identities
                result['input_artifacts']=[{'path':str(p.resolve()),'sha256':h}
                    for p,h in zip((args.first_report,args.second_report),identities)]
                atomic_json(Path(result['folder'])/'alternatives.json',result)
                print(json.dumps({'result_path':str(Path(result['folder'])/'alternatives.json'),
                                 'status':result['status'],'candidates':len(result['rendered_candidates'])},indent=2))
                return 0 if result['status']=='rendered_unvalidated_alternatives' else 2
            result=search_pulse_candidates(*reports,pulse_count=args.pulses)
            if identities!=[file_hash(p) for p in (args.first_report,args.second_report)]:
                raise ValueError('Saved music maps changed during search.')
            result['input_artifact_sha256']=identities
            result['input_artifacts']=[{'path':str(p.resolve()),'sha256':h}
                for p,h in zip((args.first_report,args.second_report),identities)]
            destination=args.output.resolve()/('transition-search-'+uuid.uuid4().hex)
            destination.mkdir(parents=True,exist_ok=False)
            atomic_json(destination/'search.json',result)
            print(json.dumps({'result_path':str(destination/'search.json'),'candidates':len(result['candidates']),
                             'pareto_candidates':len(result['comparison']['pareto_candidate_ids'])},indent=2))
            return 0
        if args.command == 'bass-pitch':
            from .source_pitch import analyze_bass_pitch
            result=analyze_bass_pitch(args.separation,args.output,timeout_seconds=args.timeout_seconds)
            print(json.dumps({'result_path':result['result_path'],'frames':len(result['frames']),'resources':result['resources']},indent=2))
            return 0
        if args.command == 'source-activity':
            from .source_activity import analyze_source_activity
            from .cache import atomic_json
            result=analyze_source_activity(args.separation)
            destination=args.output.resolve()/('source-activity-'+uuid.uuid4().hex)
            destination.mkdir(parents=True,exist_ok=False)
            atomic_json(destination/'source-activity.json',result)
            print(json.dumps({'result_path':str(destination/'source-activity.json'),'windows':len(result['windows'])},indent=2))
            return 0
        if args.command == 'doctor':
            import importlib.metadata
            result = {'python': sys.version.split()[0], 'project': str(ROOT),
                      'ffmpeg': executable('ffmpeg'), 'ffprobe': executable('ffprobe'),
                      'packages': {name: importlib.metadata.version(name) for name in ('librosa', 'numpy', 'scipy', 'soundfile')},
                      'network_required_for_analysis': False}
            print(json.dumps(result, indent=2))
            return 0
        if args.command == 'demo':
            from .demo import make_demo
            # Only this synthetic example is generated. User recordings are never modified.
            audio = make_demo(ROOT / 'input' / ('demo-' + uuid.uuid4().hex[:12]) / 'DJAI synthetic 120 BPM.wav')
            output_root = ROOT / 'outputs'
        else:
            audio, output_root = args.audio.resolve(), args.output
        print(f'Analyzing locally: {audio.name}', flush=True)
        print('Measuring the source and extracting rhythm/spectral features. First run may take longer.', flush=True)
        from .engine import analyze, save_report
        started = time.perf_counter()
        report = analyze(audio, rhythm_method=getattr(args, 'rhythm_method', 'auto'), use_cache=not getattr(args, 'no_cache', False), sound_tags=False, pitch=getattr(args, 'pitch', False))
        from .optional_branches import OptionalBranches
        branches=OptionalBranches(report)
        lyric_result = stem_result = structure_result = pitch_result = notes_result = sound_result = None
        if getattr(args, 'voice_activity', False):
            from .jobs import run_worker
            branches.run('Dedicated voice activity', 'dedicated_voice_activity', lambda: run_worker(
                audio, output_root, module='djai.veracity_activity_worker', result_name='voice-activity.json',
                parameters={}, timeout_seconds=600, memory_mib=3072))
        if getattr(args,'sound_tags',False):
            from .jobs import run_worker
            sound_result=branches.run('Vocal and instrument evidence','sound_evidence',lambda: run_worker(audio,output_root,module='djai.vocal_worker',result_name='sound-evidence.json',parameters={'model':args.sound_model,'window_seconds':args.sound_window_seconds}))
        if getattr(args,'lyrics',False):
            print('Estimating original-script text in a local worker.',flush=True)
            lyric_result = branches.invoke('Lyrics','lyrics','djai.lyrics','transcribe',audio,output_root,backend=args.lyric_model,vocal_evidence_path=sound_result['result_path'] if sound_result else None)
        if getattr(args,'stems',False) or getattr(args,'source_activity',False) or getattr(args,'bass_pitch',False):
            print('Separating broad stems in a local worker.',flush=True)
            stem_result = branches.invoke('Source separation','separation','djai.separation','separate',audio,output_root)
        if getattr(args,'source_activity',False):
            def produce_activity():
                from .source_activity import analyze_source_activity
                if stem_result is None:
                    raise ValueError('Source activity needs successful aligned separation.')
                return analyze_source_activity(Path(stem_result['result_path']))
            branches.run('Separated source activity','source_activity',produce_activity)
        if getattr(args,'bass_pitch',False):
            def produce_bass_pitch():
                from .source_pitch import analyze_bass_pitch
                if stem_result is None:
                    raise ValueError('Bass pitch needs successful aligned separation.')
                return analyze_bass_pitch(Path(stem_result['result_path']),output_root)
            branches.run('Estimated bass-stem pitch','bass_pitch',produce_bass_pitch)
        if getattr(args,'semantic_structure',False):
            print('Estimating semantic sections in a local worker.',flush=True)
            def produce_structure():
                from .structure import analyze_structure
                if (getattr(args,'stems',False) or getattr(args,'source_activity',False) or getattr(args,'bass_pitch',False)) and stem_result is None:
                    raise ValueError('Requested source separation failed; semantic dependency is unavailable.')
                return analyze_structure(audio,output_root,separation_path=stem_result['result_path'] if stem_result else None,model=args.structure_model)
            structure_result=branches.run('Functional sections','semantic_structure',produce_structure)
        if getattr(args,'detailed_pitch',False):
            from .jobs import run_worker
            pitch_result=branches.run('Detailed pitch','pitch_tracking',lambda: run_worker(audio,output_root,module='djai.pitch_worker',result_name='pitch.json',parameters={}))
        if getattr(args,'notes',False):
            from .jobs import run_worker
            notes_result=branches.run('Polyphonic notes','polyphonic_notes',lambda: run_worker(audio,output_root,module='djai.basic_pitch_worker',result_name='polyphonic-notes.json',parameters={}))
        if getattr(args,'loop_regions',False):
            branches.invoke('Loop boundary observations','loop_regions','djai.loop_regions','analyze_loop_regions',audio,branches.report)
        report=branches.finish()
        report['processing']['base_analysis_elapsed_seconds']=report['processing']['elapsed_seconds']
        report['processing']['elapsed_seconds']=round(time.perf_counter()-started,3)
        folder = save_report(report, output_root, audio)
        rhythm = report['analysis']['rhythm']
        bpm = f"{rhythm['bpm']:.1f} BPM (tentative)" if rhythm['bpm'] is not None else 'No reliable pulse estimate'
        print(f"Report {report['processing']['status']} in {report['processing']['elapsed_seconds']:.1f}s | {bpm}")
        print(f'Timeline: {folder / "report.html"}')
        print(f'Data: {folder / "analysis.json"}')
        print('Musical and text candidates remain provisional. Explicit transition rendering is available separately; autonomous DJ performance is unfinished.')
        if args.open:
            webbrowser.open((folder / 'report.html').as_uri())
        return 2 if report['processing']['status']=='partial' else 0
    except (AudioError, OSError, ValueError, RuntimeError) as exc:
        print(f'DJAI: {exc}', file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print('Analysis cancelled.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
