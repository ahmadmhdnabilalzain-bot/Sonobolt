from pathlib import Path
import sys,os,json
root=Path('/tmp/djai-el-haraka-correction-git-v2-20261014');assets=Path('/tmp/djai-el-haraka-correction-assets-20261014')
os.chdir(root);sys.path.insert(0,str(root/'src'))
os.environ.update(PYTHONPATH=str(root/'src'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
from djai.jobs import run_worker
from djai.cache import file_hash,atomic_json
from djai.intro_preparation import prepare_intro
report=run_worker(assets/'source.mp3',root/'natural-output',module='djai.intro_worker',result_name='intro.json',parameters={'mode':'vocal_evidence','language':None,'separation_path':str(assets/'separation.json'),'grid_path':str(assets/'grid.json'),'separation_sha256':file_hash(assets/'separation.json'),'grid_sha256':file_hash(assets/'grid.json')},memory_mib=3072,timeout_seconds=900)
atomic_json(root/'VOCAL-RESULT.json',report)
print(json.dumps({'voice_intervals':report['intervals'][:12],'words':report['transcription']['words'][:20]},ensure_ascii=False),flush=True)
result=prepare_intro(assets/'source.mp3',root/'natural-render1',separation_path=assets/'separation.json',grid_path=assets/'grid.json',vocal_evidence_path=Path(report['result_path']))
atomic_json(root/'NATURAL-RESULT.json',result)
print(json.dumps({'preparation_status':result['preparation_status'],'selection':result['selection']},ensure_ascii=False),flush=True)
