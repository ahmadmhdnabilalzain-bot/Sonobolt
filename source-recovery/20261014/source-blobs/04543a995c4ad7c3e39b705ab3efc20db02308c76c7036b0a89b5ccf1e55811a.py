"""Source-only allowlist/rollback preparation, never install or change Git."""
import ast, copy, difflib, hashlib, json, subprocess
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
HERE=Path(__file__).resolve().parent
PROJECTION=ROOT/'.runtime/customer-readiness-next-step/canonical128-projection'
MIGRATION=ROOT/'.runtime/canonical128-fixture-migration-preparation/q9-validation-successor'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
projection=json.loads((PROJECTION/'SOURCE-PROPOSAL.json').read_bytes())
migration=json.loads((MIGRATION/'SOURCE-PROPOSAL.json').read_bytes())
epoch=json.loads((PROJECTION/'BEFORE-EPOCH.json').read_bytes())
for row in epoch['files']:assert ref(ROOT/row['path'])==row
for key,prefix in [('production_members116','src/djai'),('permanent_members126','tests'),('script_members53','scripts')]:
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))==epoch[key]
own=PROJECTION/'proposed/src/djai/prepared_set/__init__.py'
original=own.read_bytes()
replacements={
 b'Public default remains the existing technical pilot. No caller profile knob,\nprivate import loader, second analysis pass or new grant is introduced here.':
 b'Public default refuses playable output until natural entry authority is qualified.\nNo caller profile knob, private loader, second analysis pass or new grant is added.',
 b'    Natural refusal does not silently replace the preexisting technical pilot.\n    The separate TEST result does not claim natural/product acceptance.':
 b'    Required natural-policy refusal prevents ordinary playable fallback.\n    Internal absent-flag compatibility and TEST results do not qualify natural output.'}
updated=original
for old,new in replacements.items():assert updated.count(old)==1;updated=updated.replace(old,new)
check=updated
for old,new in reversed(list(replacements.items())):check=check.replace(new,old)
assert check==original
def operational_ast(raw):
    tree=ast.parse(raw)
    del tree.body[0]
    target=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='from_reports')
    del target.body[0]
    return ast.dump(tree,include_attributes=False)
assert operational_ast(original)==operational_ast(updated)
doc_path=HERE/'docstring-successor/src/djai/prepared_set/__init__.py';save(doc_path,updated)
patch=''.join(difflib.unified_diff(original.decode().splitlines(True),updated.decode().splitlines(True),fromfile='reviewed/src/djai/prepared_set/__init__.py',tofile='docstrings/src/djai/prepared_set/__init__.py'))
save(HERE/'docstrings.patch',patch.encode())
targets=[]
for row in projection['targets']:
    after=ref(doc_path) if row['target']=='src/djai/prepared_set/__init__.py' else row['proposed']
    targets.append({'target':row['target'],'before':row['before'],'after':after,
                    'kind':'production','docstring_only_successor':row['target']=='src/djai/prepared_set/__init__.py'})
for row in migration['changes']:targets.append({'target':row['target'],'before':row['before'],'after':row['proposed'],'kind':'controlled_fixture'})
assert len(targets)==20 and len({r['target'] for r in targets})==20
for row in targets:
    path=ROOT/row['target']
    if row['before'] is None:
        try:path.lstat()
        except FileNotFoundError:pass
        else:raise AssertionError('New target already exists: '+str(path))
        row['rollback']='Remove only the exact originally created leaf after owner/body proof; preserve foreign/replaced files.'
    else:
        assert ref(path)==row['before']
        backup=HERE/'rollback-originals'/row['target'];save(backup,path.read_bytes())
        row['rollback_reference']=ref(backup)
        row['rollback']='Restore retained original bytes only if current installed owner/body is still the recorded one; otherwise stop for reconciliation.'
    assert ref(ROOT/row['after']['path'])==row['after']
status=git('status','--porcelain=v1','-z','--untracked-files=normal')
staged=git('diff','--cached','--name-only','-z')
target_paths=[r['target'] for r in targets]
entries=git('ls-files','-s','--',*target_paths)
save(HERE/'OBSERVED-GIT-STATUS.bin',status);save(HERE/'OBSERVED-TARGET-INDEX.txt',entries)
before_git={'head':git('rev-parse','HEAD').decode().strip(),'branch':git('branch','--show-current').decode().strip(),
 'index_reference':ref(ROOT/'.git/index'),'staged_paths':staged.decode().split('\0')[:-1],
 'status_reference':ref(HERE/'OBSERVED-GIT-STATUS.bin'),'target_index_entries_reference':ref(HERE/'OBSERVED-TARGET-INDEX.txt'),
 'tracked_dirty_paths':git('diff','--name-only').decode().splitlines(),
 'observation_only':'Re-read immediately before any worktree/staging/install; concurrent documentation edits are not ours to restore.'}
save(HERE/'OBSERVED-GIT.json',(json.dumps(before_git,sort_keys=True,indent=2)+'\n').encode())
assert not before_git['staged_paths'] and before_git['tracked_dirty_paths']==['docs/PROGRESS.md']
plan={'schema':'canonical128-exact20-installation-recovery-plan-v1','status':'plan_only_not_an_installer_not_authorized_for_activation',
 'base_epoch_reference':ref(PROJECTION/'BEFORE-EPOCH.json'),'current_membership':{'production':116,'tests':126,'scripts':53},
 'prospective_membership':{'production':128,'tests':126,'scripts':53},
 'observed_git_reference':ref(HERE/'OBSERVED-GIT.json'),'targets':targets,'target_count':20,'new_files':12,'replacement_files':8,
 'rollback_original_bytes':sum(r['before']['bytes'] for r in targets if r['before']),
 'candidate_total_bytes':sum(r['after']['bytes'] for r in targets),'largest_same_filesystem_stage_bytes':max(r['after']['bytes'] for r in targets),
 'storage_limit':'Sizes describe payload only, not a guaranteed free-space threshold. Recheck each host; no protected cleanup, in-place rewrite, repack or cross-filesystem rename workaround.',
 'candidate_source_proposal_reference':ref(PROJECTION/'SOURCE-PROPOSAL.json'),
 'fixture_migration_reference':ref(MIGRATION/'SOURCE-PROPOSAL.json'),
 'fullsuite_source_proposal_reference':ref(ROOT/'.runtime/canonical128-fixture-full-regression-preparation/SOURCE-PROPOSAL.json'),
 'fullsuite_source_review_reference':ref(ROOT/'.runtime/canonical128-fixture-full-regression-independent/SOURCE-REVIEW.json'),
 'fullsuite_actual_qualification_reference':None,
 'docstring_correction':{'original':ref(own),'proposed':ref(doc_path),'patch':ref(HERE/'docstrings.patch'),
  'only_module_and_from_reports_docstrings_changed':True,'remaining_AST_exact':True,'independent_peer_required':True,
  'scope':'Corrects stale documentation only. Its new body pin has no byte-identical executed fullsuite claim; new CI must admit these exact bytes.'},
 'activation_prerequisites':[
  'Root closes the current full1635 suite and independent actual qualification confirms observed outcomes, original identities/order, genuine public refusal and unchanged historical skips without masking failures.',
  'Independent source peer accepts the two-docstring-only body and explicit new pin before it becomes the final candidate.',
  'Use an isolated review worktree at the observed commit; do not overwrite the active checkout or discard docs/PROGRESS.md/untracked development work.',
  'Separately review a concrete CI/source-association update allowlist. Mandatory discovery prepare_epoch currently requires116 source/126 tests/242 rows at lines202–209. Exact20 code/fixture installation alone cannot satisfy that admission.',
  'Separately integrate the new genuine public refusal regression into a durable CI-selected path. It currently lives only in runtime regression/, and is not silently included in this20-file allowlist.',
  'Create and verify a new exact-head CI commit with the reviewed code/fixture/documentation/CI admission deltas. Old799b CI and old116 authorities remain historical.',
  'Only after exact new-head CI and independent review are accepted may root prepare and invoke the final serialized canonical installer against a fresh local/cloud owner epoch with no live jobs.'
 ],
 'installation_sequence':[
  'Resolve workspace and every target literally; reject symlinks/junctions, foreign new package directory, hardlinks or an ancestor outside the intended root. Hold original FD device/inode/mode/nlink/size/mtime/ctime and parent identities plus exact bytes.',
  'Reprove all295 current source/test/script rows and exact20 before states; hold source packets and retained eight rollback bodies. Preserve all unrelated worktree/index entries.',
  'Prepare exclusive sibling stage leaves on each target filesystem. Write/flush/fsync and verify every final proposed body before replacing any target. Metadata/backups may use an explicitly pinned separate root.',
  'Replace the8 original-owned leaves and create12 new leaves only after original parent/owner checks. Record new owners as each operation succeeds. Do not claim an atomic20-file transaction.',
  'On partial failure retain the journal and observed state, no success receipt. Restore only still-owned installed leaves from exact backups; remove only still-owned created leaves and our empty directories. Never restore over a foreign edit.',
  'Before success prove all20 installed bytes/owners, exact128/126/53 recursive membership, unchanged non-target295 rows, retained backups, and all unrelated index/worktree state. Receipt distinguishes each host and new CI commit.'
 ],
 'exclusions':['No canonical mutation or Git staging/commit/worktree creation performed by this plan.',
  'No private TEST controller/worker/provider overlay enters the20 targets.',
  'Natural positive acceptance remains missing; required refusal is a safety behavior, not a completed automatic-DJ feature.']}
save(HERE/'PLAN.json',(json.dumps(plan,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'plan':ref(HERE/'PLAN.json'),'docstrings':ref(doc_path),'backup_count':8,'targets':20}))
