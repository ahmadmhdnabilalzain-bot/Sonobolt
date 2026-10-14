"""Publish three actual media-bound cues from frozen saved model predictions."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

base=Path('/tmp/djai-three-song-demo-20261013')
source=Path('/tmp/djai-three-song-resolver-fused-20261013.py')
expected='7510d56b8bc930b9915d849e702e258f89a466439df564125e29e29a5c5f2c72'
if hashlib.sha256(source.read_bytes()).hexdigest()!=expected:raise ValueError('Frozen resolver transfer differs')
spec=importlib.util.spec_from_file_location('frozen_demo_chorus_resolver',source)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
folder=base/'cues'
folder.mkdir(exist_ok=False)
rows=[]
for track in ('rebound','already-there','the-vagabond'):
    a=base/'analysis'/track
    result=module.resolve_from_stage_files(a/'separation/result.json',a/'structure/result.json',a/'beat/result.json',lyrics_path=a/'lyrics/result.json',mix_bars=4)
    if result['transition'] is None:raise ValueError('Automatic cue unsupported: '+track)
    path=folder/(track+'.json')
    with path.open('x',encoding='utf-8') as handle:
        json.dump(result,handle,indent=2,ensure_ascii=False,allow_nan=False)
        handle.write('\n')
    rows.append({'track':track,'path':str(path),'bytes':path.stat().st_size,
        'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'cue_status':result['cue_status'],
        'native_bpm':result['estimated_native_bpm'],'protected_second_chorus_end_seconds':result['second_chorus_estimate']['protected_end_frame']/44100,
        'transition_source_seconds':[result['transition']['start_frame']/44100,result['transition']['end_frame']/44100],
        'manual_timestamp_input':False,'chorus_instruction_verified':False})
if hashlib.sha256(source.read_bytes()).hexdigest()!=expected:raise ValueError('Resolver changed while publishing')
(folder/'CUE-PUBLICATION.json').write_text(json.dumps({'status':'complete_experimental_cue_publication',
    'resolver_sha256':expected,'tracks':rows,'production_activation':False},indent=2))
print(json.dumps(rows,indent=2))
