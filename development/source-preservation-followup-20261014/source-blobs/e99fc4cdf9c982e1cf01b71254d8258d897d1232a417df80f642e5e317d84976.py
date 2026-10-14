"""One fixed secondary input view, after two preserved blind development outcomes."""
from pathlib import Path
import json,hashlib,subprocess,os
ROOT=Path('/tmp/djai-manual-cue-dev-run-20261014');REPO=ROOT/'repository';CASE=ROOT/'le-mus-e-d-air-contemporain-kptn'
HELPER=Path('/tmp/djai-intro-corpus-20261014/diagnose_vocal_stem.py')
OUTPUT=Path('/tmp/djai-kptn-fixed-stem-diagnostic-20261014')
PYTHON='/workspaces/djai-engine/.venv/bin/python'
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,j):
 with p.open('x') as f:json.dump(j,f,indent=2,allow_nan=False);f.write('\n')
summary=read(ROOT/'SUMMARY.json');freeze=read(ROOT/'BLIND-INPUT-FREEZE.json')
assert summary['completed']==2 and summary['withheld_run'] is False and summary['ground_truth_read'] is False
assert sha(ROOT/'BLIND-INPUT-FREEZE.json')==summary['blind_freeze_sha256']
assert sha(HELPER)=='288af9de952a184dca31c0cd5ed48b6f6981d51174825e0e6742484188be55d2'
assert subprocess.check_output(['git','-C',str(REPO),'rev-parse','HEAD'],text=True).strip()=='40f9399db8844d3a1d04e94c8c5c821d0df8d49e'
row=next(r for r in freeze['tracks'] if r['case_id']=='le-mus-e-d-air-contemporain-kptn');assert row['split_proposal']=='development'
assert sha(CASE/'source.mp3')==row['source_sha256']
original={str(p):sha(p) for p in (CASE/'output').rglob('*') if p.is_file()}
original[str(CASE/'RESULT.json')]=sha(CASE/'RESULT.json')
original[str(CASE/'CASE-SUMMARY.json')]=sha(CASE/'CASE-SUMMARY.json')
# Pure descriptors from the frozen blind source manifest, never labels or new producer claims.
write(CASE/'catalog-row.json',dict(row,split='development',descriptor_origin='already_frozen_blind_source_row'))
write(CASE/'acquisition.json',{'source_actual_sha256':row['source_sha256'],'source_bytes':row['source_bytes'],
 'source_original_path':row['source_path'],'source_url':row['source_url'],'license_url':row['audio_license_url'],
 'blind_input_freeze_sha256':summary['blind_freeze_sha256'],'descriptor_origin':'existing_pinned_source_copy_no_new_acquisition'})
write(ROOT/'KPTN-DIAGNOSTIC-INPUT-FREEZE.json',{'helper_sha256':sha(HELPER),'repository_commit':freeze['github_commit'],
 'source_sha256':row['source_sha256'],'unchanged_primary_file_sha256':original,'fixed_seconds':[0,60],
 'same_decoder_second_input_view':True,'human_ground_truth_read':False,'cue_acceptance_change':False,'professional_qualified':False})
env=dict(os.environ,PYTHONPATH=str(REPO/'src'),PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
command=[PYTHON,'-B',str(REPO/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',PYTHON,'-B',str(HELPER),
 '--repository',str(REPO),'--case-root',str(CASE),'--output',str(OUTPUT)]
process=subprocess.run(command,cwd=REPO,env=env,capture_output=True,text=True,timeout=660)
receipt_path=Path(process.stdout.strip().splitlines()[-1]) if process.stdout.strip() else None
receipt=read(receipt_path) if receipt_path and receipt_path.is_file() else None
unchanged=all(sha(Path(p))==h for p,h in original.items())
result={'argv':command,'exit_code':process.returncode,'guard_result_path':str(receipt_path),'guard':receipt,
 'primary_files_unchanged':unchanged,'diagnostic_output':str(OUTPUT),'automatic_cue_acceptance_change':False,'professional_qualified':False}
write(ROOT/'KPTN-DIAGNOSTIC-EXECUTION.json',result)
print(json.dumps({'exit_code':process.returncode,'guard_result_path':str(receipt_path),'primary_unchanged':unchanged,'professional_qualified':False}),flush=True)
assert process.returncode==0 and unchanged and receipt['status']=='complete' and receipt['source_inventory_unchanged'] is True
assert sha(receipt_path.parent/'stdout.txt')==receipt['stdout_sha256'] and sha(receipt_path.parent/'stderr.txt')==receipt['stderr_sha256']