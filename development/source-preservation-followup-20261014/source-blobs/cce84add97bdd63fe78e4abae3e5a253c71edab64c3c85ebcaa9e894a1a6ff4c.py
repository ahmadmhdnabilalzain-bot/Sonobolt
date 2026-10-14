"""Run one source-admitted positive vocal diagnostic outside the frozen first30."""
from pathlib import Path
import hashlib,json,importlib.util,subprocess,os

repository=Path('/tmp/djai-ci-current134-successor-20261014')
source=Path('/tmp/djai-genre-expansion-20261014/sdd-first-batch/1336433/source.mp3')
acquisition=source.parent/'RESULT.json'
driver=Path('/tmp/djai-intro-combined-candidate-20261014/run_cloud_candidate.py')
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(source)=='fb453976410495b7de7c2332e91b9a9a8efdc3422e2b908e2630337ef9816ca2'
assert source.stat().st_size==6014848
assert sha(driver)=='d0db3a200025aa020e7e4a0d0381d55f03e3a654480562534360b4af84965679'
assert subprocess.check_output(['git','-C',str(repository),'rev-parse','HEAD'],text=True).strip()=='40f9399db8844d3a1d04e94c8c5c821d0df8d49e'
assert not subprocess.check_output(['git','-C',str(repository),'diff','--name-only'],text=True).strip()
case=Path('/tmp/djai-positive-house-index-20261014');case.mkdir(exist_ok=False)
models=repository/'models'
if not models.exists():models.symlink_to('/workspaces/djai-engine/models',target_is_directory=True)
freeze={'source_sha256':sha(source),'source_bytes':source.stat().st_size,'acquisition_receipt_sha256':sha(acquisition),
        'github_source_commit':'40f9399db8844d3a1d04e94c8c5c821d0df8d49e','driver_sha256':sha(driver),
        'category':'House','recording_id':'jamendo-1336433','original_thirty_unchanged':True,
        'first_vocal_ground_truth':'unavailable','professional_qualified':False}
(case/'INPUT-FREEZE.json').write_text(json.dumps(freeze,indent=2)+'\n')
spec=importlib.util.spec_from_file_location('frozen_corpus_execution',driver)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
environment=dict(os.environ,PYTHONPATH=str(repository/'src'),PYTHONDONTWRITEBYTECODE='1',
                 DJAI_CORPUS_REPOSITORY=str(repository),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
                 OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
command=['/workspaces/djai-engine/.venv/bin/python','-B','-m','djai','prepare-intro',str(source),
         '--cue-policy','first_vocal','--headroom-policy','uniform_output_gain',
         '--vocal-pickup-policy','preserve_half_beat_pickup','--output',str(case/'output')]
result,execution=module.run_cli(command,case,environment)
assert sha(source)==freeze['source_sha256'] and sha(acquisition)==freeze['acquisition_receipt_sha256']
assert not subprocess.check_output(['git','-C',str(repository),'diff','--name-only'],text=True).strip()
(case/'RESULT.json').write_text(json.dumps({'result':result,'execution':execution,'inputs':freeze},indent=2)+'\n')
print(json.dumps({'preparation_status':result.get('preparation_status') if result else None,
                  'selection':result.get('selection',{}).get('reason') if result else None,
                  'exit_code':execution['exit_code'],'professional_qualified':False}))
raise SystemExit(0 if result and result.get('preparation_status')=='prepared_experimental' else 2)
