"""Stdlib-only sealing for three genuine supervised decoder parent controls."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/decoded-supervised-parent-control-preparation'
BASE = ROOT / '.runtime/prepared-mix-connected-union-preparation/packet'
TEST = 'tests/test_decoded_supervised_parent.py'


def record(path):
    body = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
            'sha256': hashlib.sha256(body).hexdigest()}


test_path = HERE / 'proposed' / TEST
body = test_path.read_bytes()
tree = ast.parse(body, filename=TEST)
test = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'))
assert len(test.decorator_list) == 1
decorator = test.decorator_list[0]
rows = ast.literal_eval(decorator.args[1])
assert rows == (('mp3', 44100, 2), ('flac', 48000, 2), ('wav', 48000, 1))
ids = ast.literal_eval(next(keyword.value for keyword in decorator.keywords if keyword.arg == 'ids'))
assert ids == ('mp3_stereo_44100', 'flac_stereo_48000', 'wav_mono_48000')
assert not any(isinstance(node, ast.arg) and node.arg == 'monkeypatch' for node in ast.walk(tree))
assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
               and node.func.attr == 'work' for node in ast.walk(tree))
normalizations = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute) and node.func.attr == 'normalize_render_source']
assert len(normalizations) == 1 and len(normalizations[0].args) == 3 and not normalizations[0].keywords
contexts = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name) and node.func.id == 'ExecutionContext']
assert len(contexts) == 1
assert not any(keyword.arg == 'clock' for keyword in contexts[0].keywords)
for path in (test_path, HERE / 'README.md'):
    content = path.read_bytes()
    content.decode('utf-8')
    assert content.endswith(b'\n')
    assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in content.splitlines(keepends=True))
archive = HERE / 'SOURCE.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as handle:
    info = zipfile.ZipInfo(TEST, (2026, 10, 13, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o600 << 16
    handle.writestr(info, body)
with zipfile.ZipFile(archive) as handle:
    assert handle.testzip() is None and handle.namelist() == [TEST] and handle.read(TEST) == body
references = [record(BASE / name) for name in (
    'src/djai/jobs.py', 'src/djai/prepared_set/decoded_source.py', 'src/djai/pcm_normalize_worker.py',
    'src/djai/prepared_set/authority.py', 'src/djai/mix_execution.py', 'src/djai/audio.py',
    'src/djai/cache.py', 'src/djai/automatic_analysis.py',
    'tests/test_pcm_normalize.py', 'tests/test_decoded_source.py')]
references.append(record(ROOT / 'scripts/run_guarded_check.py'))
prospective_ids = [TEST + '::' + test.name + '[' + item + ']' for item in ids]
proposal = {
    'schema': 'genuine-supervised-normalizer-parent-controls-source-v1',
    'canonical_mutations': False, 'target_imports_or_runtime_execution': False,
    'targets': [{'target': TEST, 'before': None, 'after': record(test_path)}],
    'source_archive': record(archive), 'documentation': record(HERE / 'README.md'),
    'unchanged_source_reuse_and_controls': references,
    'prospective_control_ids': prospective_ids, 'prospective_cases': 3,
    'expected_actual_normalizer_workers': 3, 'expected_actual_model_calls': 0,
    'maximum_final_renders': 0, 'input_media': 'New generated two-second tones only; no recording upload or acquisition.',
    'execution_scope': 'Reviewed caller->genuine jobs.run_worker->actual child module->FFmpeg with no monkeypatches or worker.work direct call.',
    'whole_guard_bounds': {'deadline_seconds': 600, 'process_tree_mib': 3072, 'available_floor_mib': 256,
                           'minimum_launch_mib': 1536, 'cpu_threads': 2, 'render_reserve_seconds': 90},
    'caller_context': 'One real monotonic context shared by all3cases, beginning before generation. Existing external guard retains its earlier independent global600s cap; this fixture does not restart it.',
    'metadata_to_retain': ['Three original PARENT-NORMALIZER-OBSERVATION.json files before assertions.',
                          'Three original job.json, job-status.json, normalized-pcm.json and worker.log files.',
                          'Original XML/stdout/stderr/guard/operator/runtime/source evidence; no PCM or encoded media in Git/metadata archive.'],
    'checks': ['AST parse;3 literal unique IDs and exact format matrix.', 'No monkeypatch fixture, direct work call, or fake clock.',
               'Exactly one genuine normalizer call site with default grant and one real ExecutionContext construction.',
               'ZIP CRC/member/body checks and source/document whitespace pass.'],
    'unverified': ['Independent review and all3 actual runtime cases pending.',
                   'No public MixController launch, frontend origin/inverse mapping, musical phase, broad format or music quality acceptance.',
                   'No source activation, CI, customer readiness or merge clearance.'],
}
path = HERE / 'SOURCE-PROPOSAL.json'
path.write_bytes(json.dumps(proposal, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
print(json.dumps({'proposal': record(path), 'archive': record(archive), 'test': record(test_path),
                  'documentation': record(HERE / 'README.md'), 'cases': 3}, sort_keys=True))
