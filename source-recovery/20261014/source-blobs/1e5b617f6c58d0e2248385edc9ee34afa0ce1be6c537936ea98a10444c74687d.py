"""Actual automatic rhythm/vocal preparation using frozen candidate source."""
from pathlib import Path
import os,sys,json,traceback
root=Path('/tmp/djai-intro-opening-candidate-20261014')
os.chdir(root);sys.path.insert(0,str(root/'src'))
os.environ.update(PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
from djai.cache import file_hash,atomic_json
from djai.intro_preparation import prepare_intro
original=Path('/tmp/djai-aaliyah-intro-20261014/source.mp3')
assert file_hash(original)=='53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47'
seps=list(Path('/tmp/djai-aaliyah-intro-20261014/output/analysis').glob('*/separation.json'))
assert len(seps)==1
try:
    result=prepare_intro(original,root/'aaliyah-output',separation_path=seps[0],vocal_pickup_policy='preserve_half_beat_pickup')
    atomic_json(root/'AALIYAH-CANDIDATE-RESULT.json',result)
    print(json.dumps({'preparation_status':result.get('preparation_status'),'reason':result.get('selection',{}).get('reason'),'result_path':result.get('result_path'),'professional_qualified':False}),flush=True)
except Exception as error:
    atomic_json(root/'AALIYAH-CANDIDATE-FAILURE.json',{'error':str(error),'type':type(error).__name__,'professional_qualified':False})
    traceback.print_exc();raise
