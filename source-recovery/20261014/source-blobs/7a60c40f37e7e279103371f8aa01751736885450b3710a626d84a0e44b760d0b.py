from pathlib import Path
import os,sys,json,tempfile
import numpy as np,soundfile as sf
root=Path('/tmp/djai-el-haraka-correction-git-v2-20261014');assets=Path('/tmp/djai-el-haraka-correction-assets-20261014')
sys.path.insert(0,str(root/'src'));os.environ['PYTHONPATH']=str(root/'src')
from djai.intro_selection import select_intro
from djai.intro_audio import make_intro
from djai.quality import loudness
report=json.loads((root/'VOCAL-RESULT.json').read_text());stems={n:assets/(n+'.wav') for n in ['drums','bass','other','vocals']};grid=json.loads((assets/'grid.json').read_text())
s=select_intro(stems,grid,cue_policy='first_vocal',vocal_evidence=report)
print(json.dumps(s,ensure_ascii=False),flush=True)
with tempfile.TemporaryDirectory(dir='/tmp') as temporary:
    d=Path(temporary);cue=s['cue_source_frame']
    with sf.SoundFile(assets/'canonical.wav') as stream:stream.seek(cue);body=stream.read(s['source_end_frame']-s['source_start_frame'],dtype='float32',always_2d=True)
    sf.write(d/'body.wav',body,44100,subtype='FLOAT');print('REFERENCE',json.dumps(loudness(d/'body.wav',len(body)/44100)),flush=True)
    for i,c in enumerate(s['candidates']):
        a,b=c['source_start_frame'],c['source_end_frame'];parts={}
        for n in ['drums','bass','other']:
            with sf.SoundFile(stems[n]) as stream:stream.seek(a);parts[n]=stream.read(b-a,dtype='float32',always_2d=True)
        base,effect,construction=make_intro(parts['drums'],parts['bass'],parts['other'],44100,c['bar_offsets_frames'])
        sf.write(d/'base.wav',base[:len(base)//2],44100,subtype='FLOAT');sf.write(d/'combined.wav',base+effect,44100,subtype='FLOAT')
        print('CANDIDATE',json.dumps({'ordinal':i,'source':c,'phrase':loudness(d/'base.wav',len(base)/2/44100),'combined':loudness(d/'combined.wav',len(base)/44100),'processing':construction},ensure_ascii=False),flush=True)
