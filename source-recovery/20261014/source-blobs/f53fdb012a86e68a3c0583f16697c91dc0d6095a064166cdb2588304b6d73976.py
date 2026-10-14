"""Exact source-only peer; no target/native/audio execution."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
DIR = ROOT / '.runtime/three-song-second-chorus-demo/render_driver'
OUT = ROOT / '.runtime/three-song-second-chorus-demo/analysis_driver/review'


def functions(path):
    return {node.name: ast.dump(node, include_attributes=False) for node in ast.parse(path.read_bytes()).body
            if isinstance(node, (ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}


proposal_path = DIR / 'SOURCE-PROPOSAL.json'
body = proposal_path.read_bytes()
assert len(body) == 7361 and hashlib.sha256(body).hexdigest() == 'ae2db950a0ffc1585d0bce5c1bccfcea854b5989e64d36f493e2a141ac6d937f'
proposal = json.loads(body)
for row in proposal['files']:
    data = Path(row['path']).read_bytes()
    assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256']
    if row['path'].endswith('.py'): ast.parse(data)
old = functions(DIR / 'source-epoch-2/demo_assets.py')
new = functions(DIR / 'demo_assets.py')
assert old.keys() == new.keys()
assert [name for name in old if old[name] != new[name]] == ['admit_backend']
old_builder = functions(DIR / 'operator/build_demo_input.before_help_returncode.py')
new_builder = functions(DIR / 'operator/build_demo_input.py')
assert old_builder.keys() == new_builder.keys()
assert [name for name in old_builder if old_builder[name] != new_builder[name]] == ['build']
prior_review = json.loads((OUT / 'RENDER-SOURCE-REVIEW.json').read_bytes())
for row in prior_review['files']:
    if Path(row['path']).name in ('demo_plan.py','demo_render.py','demo_pcm.py','test_demo_plan.py','test_demo_assets.py'):
        data = (DIR / Path(row['path']).name).read_bytes()
        assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256']
receipt = {'status':'CLEAR_NARROW_HELP_STATUS_SOURCE_SUCCESSOR_ONLY',
           'source_proposal':{'path':str(proposal_path.relative_to(ROOT)),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()},
           'checks':{'all_proposal_files_SHA_AST':'exit 0',
                     'changed_runtime_function_AST_only':['demo_assets.admit_backend','build_demo_input.build'],
                     'all_other_runtime_functions_and_old_render_schedule_tests_unchanged':True,
                     'reviewer_native_target_audio_or_cloud_execution':0},
           'findings':['Only native capability observations admit the freshly observed strict version0/help2 convention.',
                       'Renderer requires integer0/2 declarations, exact per-probe returns, exact frozen payload hashes, version3.1.2 and all required help capability tokens.',
                       'Audio transform return0 checks and original timemap/source/owner/publication behavior remain unchanged.',
                       'Reached metadata probe controls cover success0/2 and refusal of help1, changed help bytes and declared help0. These are source-stub controls, not native execution.'],
           'parent_reported_actual_failure':'Original attempt failed before input/output creation due help2 convention; failed guard logs retained.',
           'conditions':['Root validates exact newly copied epoch, original fresh run-v1 paths and single numerical slot under original guard.'],
           'unverified':['Actual retry and final mix','Executed phase, isolation and quality','Full engine/CI/merge readiness']}
destination = OUT / 'HELP-STATUS-SOURCE-REVIEW.json'
destination.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
data = destination.read_bytes()
print(json.dumps({'path':str(destination),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}))
