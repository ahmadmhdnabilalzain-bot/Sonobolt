"""Metadata-only source/API verification. Never runs target code."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
OUT = ROOT / '.runtime/three-song-second-chorus-demo/analysis_driver'
PACKET = ROOT / '.runtime/prepared-mix-render-recovery-preparation/module-binding-four-successor/packet/src/djai'
driver = OUT / 'analyze_song_stage.py'
body = driver.read_bytes()
tree = ast.parse(body, filename=str(driver))
compile(tree, str(driver), 'exec')
assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
               and node.func.id in {'eval', 'exec'} for node in ast.walk(tree))
assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
               and node.func.attr.startswith('install_') for node in ast.walk(tree))
assert b"sys.path.insert(0, str(root / 'src'))" in body
assert b"os.environ['PYTHONPATH'] = str(root / 'src')" in body
assert b"run_worker(canonical" in body
assert b"module='djai.rhythm_worker'" in body
assert b"cpu_threads': 2" in body
assert b"deadline = started + 590" in body
paths = [driver, OUT / 'README.md', ROOT / 'scripts/run_guarded_check.py']
for name in ['separation.py', 'stem_model.py', 'stems_worker.py', 'rhythm_worker.py',
             'models.py', 'engine.py', 'automatic_analysis.py', 'jobs.py', 'structure.py',
             'structure_worker.py', 'structure_model.py', 'lyrics.py', 'lyrics_worker.py',
             'vocal_worker.py', 'turbo_int8_model.py', 'tag_model.py']:
    paths.append(PACKET / name)
rows = []
for path in paths:
    content = path.read_bytes()
    if path.suffix == '.py':
        ast.parse(content, filename=str(path))
    rows.append({'path': str(path.relative_to(ROOT)), 'bytes': len(content),
                 'sha256': hashlib.sha256(content).hexdigest()})
assert b"'djai.rhythm_worker': 'rhythm-model.json'" in (PACKET / 'jobs.py').read_bytes()
assert b'rhythm_threads' in (PACKET / 'engine.py').read_bytes()
assert b"job.get('model','cnn6')" in (PACKET / 'vocal_worker.py').read_bytes()
assert b'word_timestamps=True' in (PACKET / 'lyrics_worker.py').read_bytes()
receipt = {'status': 'AUTHOR_SOURCE_METADATA_CHECKS_ONLY', 'rows': rows,
           'checks': {'driver_ast_parse_and_compile': True, 'no_target_imports_or_execution': True,
                      'proven142_worker_and_thread_api_present': True, 'canonical_cnn6_and_word_timestamps_present': True,
                      'explicit_isolated_driver_and_child_source_bootstrap': True,
                      'beat_on_real_separated_canonical': True},
           'unverified': ['Actual runtime imports, models, stages and audio results',
                          'Enclosing guard and fresh cloud source/runtime/model identity',
                          'Independent peer review and current-song semantic correctness'],
           'numerical_jobs_dispatched': 0, 'cloud_actions': 0, 'downloads': 0}
destination = OUT / 'SOURCE-PROPOSAL.json'
destination.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
content = destination.read_bytes()
print(json.dumps({'path': str(destination), 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest(),
                  'driver_bytes': len(body), 'driver_sha256': hashlib.sha256(body).hexdigest(), 'metadata_exit': 0}))
