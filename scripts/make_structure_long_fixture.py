"""Explicit repeated-stem fixture for long-window mechanics, not musical accuracy."""
import argparse
import json
from pathlib import Path
import soundfile as sf
from djai.cache import atomic_json,file_hash

parser=argparse.ArgumentParser()
parser.add_argument('separation',type=Path)
parser.add_argument('destination',type=Path)
parser.add_argument('--copies',type=int,default=2)
args=parser.parse_args()
if not 2 <= args.copies <= 5:
    raise ValueError('Use 2–5 repeated copies.')
original=json.loads(args.separation.read_text(encoding='utf-8'))
destination=args.destination.resolve()
destination.mkdir(parents=True,exist_ok=False)
def repeat(source,target):
    with sf.SoundFile(source) as reader, sf.SoundFile(target,mode='x',samplerate=reader.samplerate,channels=reader.channels,subtype='FLOAT') as writer:
        for _ in range(args.copies):
            reader.seek(0)
            for block in reader.blocks(blocksize=16384,dtype='float32',always_2d=True):
                writer.write(block)
source=destination/'repeated-source.wav'
repeat(original['canonical_path'],source)
result=dict(original)
result.update(source=str(source),source_sha256=file_hash(source),canonical_path=str(source),canonical_sha256=file_hash(source),
              canonical_frames=original['canonical_frames']*args.copies,duration_seconds=original['duration_seconds']*args.copies,
              fixture={'kind':'repeated existing source and stems','copies':args.copies,'parent_separation':str(args.separation.resolve()),
                       'scope':'Long-window resource/timeline mechanics only; not independently separated or annotated music.'})
result['stems']=[]
for stem in original['stems']:
    target=destination/(stem['name']+'.wav')
    repeat(stem['path'],target)
    result['stems'].append(dict(stem,path=str(target),sha256=file_hash(target),frames=stem['frames']*args.copies))
atomic_json(destination/'separation.json',result)
print(destination)
