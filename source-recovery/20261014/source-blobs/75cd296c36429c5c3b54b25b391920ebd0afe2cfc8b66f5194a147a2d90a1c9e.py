"""Stdlib-only metadata receipt; never imports or executes the engine."""
from pathlib import Path
import hashlib
import json

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
OUT = ROOT / '.runtime/three-song-second-chorus-demo/chorus-source-audit'
paths = [
    'src/djai/structure.py', 'src/djai/structure_worker.py',
    'src/djai/semantic.py', 'src/djai/structure_model.py',
    'src/djai/lyrics.py', 'src/djai/lyrics_worker.py',
    'src/djai/lyric_recurrence.py', 'src/djai/structure_evaluation.py',
    'benchmarks/salami-pilot/ensemble-evaluation.json',
    'benchmarks/salami-pilot/1054-htdemucs-fold0-guarded-evaluation.json',
    'benchmarks/salami-pilot/1054-htdemucs-fold0-raw-evaluation.json',
    'benchmarks/salami-pilot/1078-fold0-window60-evaluation.json',
    'benchmarks/salami-pilot/1054-functions-1.txt',
    'benchmarks/salami-pilot/1054-functions-2.txt',
    'outputs/job-b57c3eca5a2446d783822ac6c350d128/structure.json',
    'development/structure-reference-evaluation-candidate/README.md',
    'development/structure-reference-evaluation-candidate/SAVED-PREDICTIONS.md',
    'development/chorus-occurrence-evaluation-candidate/DESIGN.md',
    'development/chorus-occurrence-evaluation-candidate/ACTUAL-GREEN.md',
    '.runtime/three-song-second-chorus-demo/chorus-source-audit/CHORUS-SOURCE-AUDIT.md',
]
rows = []
for rel in paths:
    body = (ROOT / rel).read_bytes()
    if rel.endswith('.json'):
        json.loads(body)
    rows.append({'path': rel, 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()})
p = json.loads((ROOT / paths[14]).read_bytes())
assert p['source_sha256'] == 'fe4c1c587c19d11e6bddf5e81fd20504329041435632d9d14614102179007f7d'
assert rows[14]['sha256'] == 'a025ede631aa10bb1a4323a5bb706729e394741973f50d90e49f07265ef5f412'
choruses = [r for r in p['segments'] if r['candidate_label'] == 'chorus']
assert [(r['start_seconds'], r['end_seconds']) for r in choruses] == [(6.73, 48.87), (127.66, 156.71)]
assert any(r['candidate_label'] is None and r['raw_label'] == 'chorus' and r['start_seconds'] == 67.2 for r in p['segments'])
evaluation = json.loads((ROOT / paths[8]).read_bytes())
assert evaluation['prediction_sha256'] == rows[14]['sha256']
assert evaluation['status'] == 'development_comparison'
receipt = {
    'status': 'SOURCE_AND_SAVED_METADATA_ONLY',
    'task': 'Automatic second-chorus estimator for actual three ordinary songs demo',
    'rows': rows,
    'checks': {
        'all_named_files_read_and_sha256_pinned': True,
        'named_json_parsed': True,
        'saved_prediction_identity_matches_evaluation': True,
        'guarded_ordinal_counterexample_reproduced_by_metadata': True,
        'target_imports_or_tests': 0, 'audio_or_model_execution': 0,
        'cloud_or_external_actions': 0,
    },
    'findings': [
        'Current guarded candidate ordinal is insufficient to enforce second chorus.',
        'All-In-One functional model plus genuine lyric/acoustic corroboration can propose a cue; uncertainties and provenance must remain visible.',
        'Lyric recurrence is explicitly not instruction eligible and cannot be promoted to chorus truth.',
        'Real waveform and actual-song semantic outcome remain unverified in this source audit.',
    ],
    'clearance': {'current_song_cue': False, 'actual_audio': False, 'full_engine': False, 'CI_merge': False},
}
destination = OUT / 'SOURCE-REVIEW.json'
destination.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
body = destination.read_bytes()
print(json.dumps({'receipt': str(destination), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(), 'checks_exit': 0}))
