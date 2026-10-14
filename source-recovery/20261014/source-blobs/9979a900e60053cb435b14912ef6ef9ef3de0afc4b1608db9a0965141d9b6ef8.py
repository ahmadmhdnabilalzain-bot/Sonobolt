"""One-use explicit reviewed source/evidence staging; never commits or merges."""
import hashlib,json,subprocess
from pathlib import Path
root=Path.cwd()
def git(*args):return subprocess.check_output(['git',*args],cwd=root)
assert git('rev-parse','HEAD').decode().strip()=='524b1deeddbe176b20a175de13b7d55ca4b92c51'
assert git('branch','--show-current').decode().strip()=='codex/generated-intro-paired-verification'
assert not git('diff','--cached','--name-only','-z')
assert git('config','--get','remote.origin.url').decode().strip() in ('https://github.com/ahmadmhdnabilalzain-bot/djai-engine.git','git@github.com:ahmadmhdnabilalzain-bot/djai-engine.git')
registry='evidence/cloud/2026-10-07/RECEIPTS.json'
data=json.loads((root/registry).read_bytes());base=json.loads(git('show','HEAD:'+registry))
assert len(base['files'])==1213 and len(data['files'])==1395 and data['files'][:1213]==base['files']
paths=['src/djai/automatic_analysis.py','src/djai/mix_job.py','src/djai/set_planner.py','src/djai/word_execution.py','tests/test_hdemucs_admission.py','tests/test_paired_word_overlap.py','tests/fixtures/paired-word/set_planner.py.txt','tests/fixtures/paired-word/word_execution.py.txt','AGENTS.md','PLAN.md','docs/ACTIVE-CHECKPOINT.md','docs/CAPABILITIES.md','docs/PROGRESS.md',registry]
for row in data['files'][1213:]:
 n=row['tracked_path'];assert n.startswith('evidence/cloud/2026-10-09/') and '..' not in Path(n).parts
 b=(root/n).read_bytes();assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256'];paths.append(n)
assert len(paths)==len(set(paths))==196
pins=json.loads((root/'.runtime/HDEMUCS-ADMISSION-INTEGRATED-PINS.json').read_bytes())
for n,row in pins['files'].items():
 b=(root/n).read_bytes();assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
buffers={n:(root/n).read_bytes() for n in paths}
assert all((root/n).resolve().is_relative_to(root.resolve()) and not (root/n).is_symlink() and len(b)<=32*1024**2 for n,b in buffers.items())
folder=root/'.runtime/VERIFIED-PRODUCTION-PR-STAGING';folder.mkdir(exist_ok=False)
manifest={'schema':'explicit-verified-production-pr-staging-v1','status':'reviewed_source_and_evidence_pending_exact_commit_ci','branch':'codex/generated-intro-paired-verification','merge_permitted':False,'scope':'Four production modules/two permanent tests/two witnesses/docs/182 exact registered metadata; no private experimental code/runtime/media/models.','files':{n:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in buffers.items()}}
with (folder/'MANIFEST.json').open('xb') as f:f.write((json.dumps(manifest,indent=2)+'\n').encode())
pathspec=folder/'PATHS.nul'
with pathspec.open('xb') as f:f.write(b''.join(n.encode()+b'\0' for n in paths))
subprocess.run(['git','add','--pathspec-from-file='+str(pathspec),'--pathspec-file-nul'],cwd=root,check=True)
assert sorted(git('diff','--cached','--name-only','-z').decode().split('\0')[:-1])==sorted(paths)
for n,b in buffers.items():assert git('show',':'+n)==b and (root/n).read_bytes()==b
subprocess.run(['git','diff','--cached','--check'],cwd=root,check=True)
print(json.dumps({'explicit_staged_files':196,'new_evidence_files':182,'prior_registry_prefix_preserved':1213,'all_index_buffers_literal':True,'commit_push_merge_performed':False}))
