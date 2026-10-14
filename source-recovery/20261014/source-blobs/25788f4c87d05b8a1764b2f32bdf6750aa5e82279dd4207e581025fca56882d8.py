"""Read-only source/AST evidence and audit sealing; no target imports."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/three-song-second-chorus-demo/intro-path-audit'
KERNELS = ROOT / '.runtime/prepared-mix-connected-union-preparation/packet'
SPEC = (
    (ROOT / 'src/djai/htdemucs_model.py', ('installed_htdemucs', 'load_htdemucs', '_restricted_package')),
    (ROOT / 'src/djai/htdemucs_worker.py', ('work', 'mono_statistics', 'stream_predictions')),
    (ROOT / 'src/djai/structure_model.py', ('installed_structure_model', 'load_structure_model')),
    (ROOT / 'src/djai/structure_worker.py', ('work',)),
    (ROOT / 'src/djai/semantic.py', ('section_candidates',)),
    (ROOT / 'src/djai/mix_instructions.py', ('parse_mix_instructions',)),
    (ROOT / 'src/djai/set_planner.py', ('plan_mix',)),
    (ROOT / 'src/djai/pulse_cycles.py', ('observe_pulse_cycles', '_anchors')),
    (ROOT / 'src/djai/audio.py', ('decode_file', 'load_audio')),
    (ROOT / 'src/djai/render.py', ('render_transition',)),
    (KERNELS / 'src/djai/models.py', ('beat_this_rhythm',)),
    (KERNELS / 'src/djai/engine.py', ('analyze',)),
    (KERNELS / 'src/djai/prepared_set/decision_authority.py', ('unique_original_proofs',)),
    (KERNELS / 'src/djai/prepared_set/natural_execution.py', ('prepare_natural_components', 'prepare_natural_clock_asset', 'render_natural_set')),
    (KERNELS / 'src/djai/prepared_set/natural_producer.py', ('produce',)),
    (KERNELS / 'src/djai/prepared_set/natural_program.py', ('build_natural_program', '_event')),
    (KERNELS / 'src/djai/prepared_set/tempo_clock.py', ('_ramp',)),
    (KERNELS / 'src/djai/prepared_set/component_deck.py', ('_pack_components', '_execute_clock_asset', 'prepare_clock_asset')),
    (KERNELS / 'src/djai/prepared_set/render_set.py', ('_verify_assets', '_render_verified', 'render_set')),
)


def record(path):
    body = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
            'sha256': hashlib.sha256(body).hexdigest()}


references = []
for path, names in SPEC:
    body = path.read_bytes()
    tree = ast.parse(body, filename=str(path))
    symbols = []
    for name in names:
        node = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
        symbols.append({'name': name, 'line': node.lineno, 'end_line': node.end_lineno,
                        'ast_sha256': hashlib.sha256(ast.dump(node, include_attributes=False).encode('utf-8')).hexdigest()})
    references.append({**record(path), 'symbols': symbols})
document = HERE / 'INTRO-PATH-AUDIT.md'
body = document.read_bytes()
assert body.endswith(b'\n')
assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in body.splitlines(keepends=True))
reference_path = HERE / 'SOURCE-REFERENCES.json'
reference_path.write_bytes(json.dumps({'schema': 'three-song-demo-intro-source-references-v1',
    'target_imports': 0, 'numerical_calls': 0, 'references': references},
    sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
audit = {'schema': 'actual-three-song-second-chorus-intro-path-audit-v1',
    'scope': 'Only actual3song estimatedsecondchorus/eightbar same-sourceinstrumentalentry demo; earlier work preserved.',
    'status': 'source_path_identified_actual_execution_pending', 'canonical_mutations': False,
    'target_imports': 0, 'numerical_calls': 0, 'model_loads': 0, 'audio_read_or_uploads': 0,
    'documentation': record(document), 'source_references': record(reference_path),
    'minimal_reuse': [
        {'stage': 'decode_and_genuine_stems', 'symbols': ['htdemucs_model.installed_htdemucs', 'htdemucs_model.load_htdemucs', 'htdemucs_worker.work'],
         'facts': 'Use retained full44.1k stereo canonical WAV as audible original and beat-input domain; actual aligned drums/bass/other/vocals.',
         'limit': 'Installation/loading/whole-source performance not executed here; stem exclusion is not residual voice absence.'},
        {'stage': 'actual_estimated_sections', 'symbols': ['structure_worker.work', 'semantic.section_candidates'],
         'facts': 'Second chorus derived from actual candidate groups/occurrence numbers, never manual timestamps or fabricated verified labels.',
         'limit': 'Classifier vocabulary/scores uncalibrated; unresolved second chorus remains unresolved.'},
        {'stage': 'eight_estimated_bar_support', 'symbols': ['models.beat_this_rhythm', 'pulse_cycles.observe_pulse_cycles'],
         'facts': 'Nine increasing real estimated downbeat anchors with four estimated quarter-note pulses per interval; preserve actual model/input/alternatives.',
         'limit': 'Physical meter/beat-unit and phase unknown; use reviewed CPU2 opt-in, not older4thread default.'},
        {'stage': 'component_timeline_master_physics', 'symbols': ['component_deck._pack_components', 'tempo_clock._ramp',
             'component_deck._execute_clock_asset', 'render_set._verify_assets', 'render_set._render_verified', 'decision_authority.unique_original_proofs'],
         'facts': 'Distinct experimental graph/schema/status; real same-source stems, exact frame/header/owner joins, smoothstepbass/fullfade and measured output.',
         'limit': 'No TEST/natural fakepolicy. Actual compatible local timemap executable/version/help and original allowance required.'}],
    'minimal_missing_links': [
        'Root actual runtime/model/input/backend usability probe.',
        'Source-bound actual separation/beat/section artifacts in one canonical render domain.',
        'Experimental sourcebound secondchorus-constrained allocator and explicit originalstart/handoff interpretation.',
        'Thin experimental physical-proof wrapper retaining all production admission gates.',
        'Actual output waveform/splice/tempo/peak/residual observations and exported audio.'],
    'critical_existing_route_limits': [
        'Ordinary set_planner rejects mandatory verified secondchorus instructions.',
        'Natural producer requires calibration and rejects nonempty instructions; cannot fake its catalogue.',
        'Natural allocator incomingoriginal starts at selectedcopiedwindow, not necessarilysongbeginning.',
        'Public timemap wrappers pinLinuxbackend; sharedexecutionkernel itself accepts caller-proved backendpath.',
        'Incoming modeled accompaniment may contain vocalleakage even with onlyone dryoriginalowner.'],
    'suggested_output_status': 'complete_experimental_estimated_demo',
    'production_ready': False, 'musical_quality_certified': False,
    'unverified': ['All real models, inputs, inference, selectedchoruses/bars, timemapbackend, outputaudio andwaveformquality.',
                   'No new resource/timecap, publicproductionactivation, CI ormergeclearance.'],
    'checks': ['Nineteen realsource bodies ASTparsed and exactsymbols/line/ASTbody hashes recorded.',
               'Documentationfinalnewline/no trailingwhitespace verified; no targetimports or execution.']}
path = HERE / 'INTRO-PATH-AUDIT.json'
path.write_bytes(json.dumps(audit, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
print(json.dumps({'audit': record(path), 'references': record(reference_path), 'document': record(document),
                  'source_files': len(references)}, sort_keys=True))
