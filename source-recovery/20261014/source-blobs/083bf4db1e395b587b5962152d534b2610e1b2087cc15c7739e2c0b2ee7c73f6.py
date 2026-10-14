"""Source-bound independent installed-model rhythm diagnostic, not approval."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
import sys
import gc
import ctypes
import numpy as np

ROOT=Path('/tmp/djai-aaliyah-intro-20261014')
os.chdir(ROOT)
sys.path.insert(0,str(ROOT/'src'))
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1')
from djai.cache import file_hash,atomic_json
from djai.audio import probe
from djai.structure_model import load_structure_model
from djai.structure_features import stem_spectrogram
from djai.intro_preparation import grid_from_report
import torch
from allin1_infer.spectrogram import STEM_NAMES
from allin1_infer.postprocessing.metrical import postprocess_metrical_structure

source=ROOT/'source.mp3'
identity=file_hash(source)
assert identity=='53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47'
records=[]
for path in (ROOT/'output/analysis').glob('*/separation.json'):
    record=json.loads(path.read_text())
    if record.get('status')=='complete' and record.get('source_sha256')==identity:
        records.append((path,record))
assert len(records)==1
separation_path,separation=records[0]
bindings={source:identity,separation_path:file_hash(separation_path)}
spectra=[]
features={}
for name in STEM_NAMES:
    stem=next(row for row in separation['stems'] if row['name']==name)
    path=Path(stem['path'])
    assert file_hash(path)==stem['sha256']
    bindings[path]=stem['sha256']
    feature,record=stem_spectrogram(path)
    assert record['sample_frames']==separation['canonical_frames']
    spectra.append(feature)
    features[name]=record
spec=np.stack(spectra)
model,manifest=load_structure_model()
torch.set_num_threads(2)
fps=float(model.cfg.fps)
# This diagnostic resolves the opening metrical level only. Its fixed
# 90-second evidence coverage is explicit; later source beats are unknown.
spec=spec[:,:min(spec.shape[1],round(90*fps)),:]
total=spec.shape[1]
window=round(60*fps)
hop=round(36*fps)
probabilities=np.zeros((2,total),dtype=np.float64)
normalization=np.zeros(total,dtype=np.float64)
windows=[]
for start in range(0,total,hop):
    end=min(total,start+window)
    with torch.inference_mode():
        output=model(torch.from_numpy(spec[:,start:end,:]).unsqueeze(0))
        p=np.stack([torch.sigmoid(output.logits_beat[0]).cpu().numpy(),
                    torch.sigmoid(output.logits_downbeat[0]).cpu().numpy()])
    assert p.shape==(2,end-start) and np.isfinite(p).all()
    weights=np.maximum(np.hanning(end-start),.001)
    probabilities[:,start:end]+=p*weights
    normalization[start:end]+=weights
    windows.append({'start_feature_frame':start,'end_feature_frame':end})
    atomic_json(ROOT/'ALLINONE-PROGRESS.json',{'processed_seconds':end/fps,'duration_seconds':total/fps})
    if end==total:break
assert (normalization>0).all()
probabilities/=normalization[None,:]
config=model.cfg
# Release neural inference buffers before the DBN's separate memory phase.
# Preserve the same process-tree ceiling and the full native source timeline.
del model,spec,spectra,feature,output,p,weights
gc.collect()
ctypes.CDLL(None).malloc_trim(0)
bounded=np.clip(probabilities,1e-7,1-1e-7)
logits=torch.from_numpy(np.log(bounded/(1-bounded)).astype(np.float32))
decoded=postprocess_metrical_structure(SimpleNamespace(logits_beat=logits[:1],logits_downbeat=logits[1:]),config)
for values in (decoded['beats'],decoded['downbeats']):
    assert all(np.isfinite(value) and 0<=value<=separation['duration_seconds'] for value in values)
    assert all(a<b for a,b in zip(values,values[1:]))
for path,expected in bindings.items():assert file_hash(path)==expected
report={'status':'complete','source_sha256':identity,'source':dict(probe(source),sha256=identity),
        'analysis':{'rhythm':{'status':'estimated','coverage_seconds':[0,total/fps], 'beats_seconds':decoded['beats'],
                              'downbeats_seconds':decoded['downbeats'],'beat_positions':decoded['beat_positions'],
                              'method':'Installed All-In-One fold0 metrical heads, weighted window probabilities then native DBN decoder'}},
        'model':manifest,'decoder_configuration':{'fps':fps,'best_threshold_downbeat':float(config.best_threshold_downbeat),
                                                  'meters':[3,4],'window_seconds':60,'hop_seconds':36,'windows':windows},
        'features':features,'dependencies_sha256':{str(p):h for p,h in bindings.items()},
        'script_sha256':file_hash(Path(__file__)),'professional_qualified':False,
        'limitations':['Metrical heads are model estimates, not annotated beat truth.',
                       'Only the first 90 seconds are covered; this cannot certify full-song rhythm.',
                       'Windowing and HDEMUCS preprocessing differ from publisher full-track HTDemucs preprocessing.',
                       'Independent backend is diagnostic; disagreement is not resolved by deleting failed anchors.']}
atomic_json(ROOT/'ALLINONE-RHYTHM.json',report)
grid=grid_from_report(report,44100)
atomic_json(ROOT/'ALLINONE-GRID.json',grid)
print(json.dumps({'status':'diagnostic_complete','grid_status':grid['status'],
                  'beats':len(decoded['beats']),'downbeats':len(decoded['downbeats']),
                  'early_beats':decoded['beats'][:20],'early_downbeats':decoded['downbeats'][:10],
                  'beats_per_bar':grid.get('beats_per_bar'),'professional_qualified':False}))
