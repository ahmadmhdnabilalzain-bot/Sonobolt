"""Metadata routing for same-source native/CI verification; no activation."""
import hashlib
import json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI');BASE=Path(__file__).parent
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
old=ROOT/'.runtime/canonical128-ci-migration-preparation/recursive-archive-successor/SOURCE-PROPOSAL.json'
prior=json.loads(old.read_bytes());assert prior['target_count']==62
consumer_targets=[row['target'] for row in prior['targets'] if not row['target'].startswith('src/djai/') and not row['target'].startswith('tests/')]
record={'schema':'same-source142-native-ci-publication-routing-draft-v1','status':'planned_no_native_execution_CI_publication_activation_or_clearance',
 'source_input':ref(ROOT/'.runtime/prepared-mix-render-recovery-preparation/module-binding-four-successor/SOURCE-PROPOSAL.json'),
 'prior_ci_candidate':ref(old),'actual_workflow':ref(ROOT/'.github/workflows/verify.yml'),
 'source_counts':{'recursive_production':142,'flat_guard_production':119,'permanent_test_python':140,'scripts':53,'code_epoch_python':335,'full_case_set':1718},
 'steps':[
  {'step':1,'action':'Qualify original four corrected render results against exact source/import fix, unchanged assertions, actual output identities and guard ownership.','acceptance':'All four passed, complete original frame/terminal, exact full75-second PCM and source-owned transition observations; zero missing outputs or recategorized failures.'},
  {'step':2,'action':'Finalize one full1718 guard or disjoint1713+5 source-identical guards from measured render time; retain original600/3072/twoCPU cap.','acceptance':'Every permanent case identity covered once in declared full-regression union, disjoint explicit shards if used, original1634 sequence comparison accounted, all failures and skip reasons retained.'},
  {'step':3,'action':'Independently qualify original full-regression metadata, source manifests, runtime/model/tool owner proofs and genuine parent refusal.','acceptance':'Full source142 and test140/script53 recursive owners unchanged before/after; flat119 guard proof scope explicit; refusal retains exit2/cleanup/original-source/no-render assertions.'},
  {'step':4,'action':'Prepare one current142/140/53 publication epoch and replay association successor, deriving complete closure from exact final source.','targets':consumer_targets,'acceptance':'Every current-source consumer/replay target agrees on actual derived335 Python epoch and exact current closure; old128/127/308/547 receipts remain historical and are not relabelled. Additional metadata/publication counts must be measured, not guessed.'},
  {'step':5,'action':'Apply independently reviewed explicit installation allowlist to isolated worktree with before hashes, preserve installed128 journal/backups and dirty unrelated work.','acceptance':'Fresh diff and source epoch show only declared final union/consumer changes; no force/reset/blanket staging or concurrent-source overwrite.'},
  {'step':6,'action':'Exercise actual local Windows native/customer path and Linux public2/3/20 gates for exact final source.','targets':['scripts/verify_native_mix.py','scripts/verify_autonomous_mix.py','src/djai/mix_controller.py','src/djai/mix_gui.py'],
   'acceptance':'Mandatory positive completion/output/cleanup gates retain their original positive requirements; a truthful unsupported result is negative coverage and cannot replace ready-to-download mix acceptance.'},
  {'step':7,'action':'Publish reviewed source on a codex/ branch through the existing draft pull request, retain auto-merge disabled, attach exact resulting PR.','acceptance':'Source-only Git diff/whitespace/project checks passed, ignored originals/models/environments/generated media excluded, exact commit and affected files documented.'},
  {'step':8,'action':'Run all applicable CI groups on that exact proposed head, including selected native/public/effects/repair/transport/CPU checks required by project policy.','targets':['.github/workflows/verify.yml'],
   'acceptance':'Base Ubuntu and Windows plus required selected groups and verified integration all successful at current PR head; cancelled/skipped/unselected/stale runs do not clear required groups.'},
  {'step':9,'action':'Recheck exact PR head, fresh required integration qualification, independent review and all applicable required check conclusions immediately before merge.','acceptance':'Fully green verified exact-head CI and required customer-positive checks; source mutations invalidate earlier clearance. Readiness remains separate from a controlled software-suite pass.'},
  {'step':10,'action':'After verified source publication, derive explicit redundant-local-file cleanup allowlist and prove preserved active work/media/models/environments/evidence.','acceptance':'Only proven redundant paths removed, literal resolved targets checked, fresh post-mutation preservation receipt; Git source publication alone does not preserve ignored assets.'}
 ],
 'current_boundary':'The application catalogue remains unqualified. Four synthetic controlled renders and a genuine default refusal can verify mechanics, but cannot satisfy real customer-positive/native/artistic acceptance or declare engine ready.',
 'not_performed':['No source/CI consumer installation, target import, numerical/model call, native verification, cloud action, Git publication, merge or deletion.']}
body=(json.dumps(record,indent=2,sort_keys=True)+'\n').encode();p=BASE/'NATIVE-CI-PUBLICATION-ROUTING-DRAFT.json'
with p.open('xb') as f:f.write(body)
assert p.read_bytes()==body
print(json.dumps(ref(p)))
