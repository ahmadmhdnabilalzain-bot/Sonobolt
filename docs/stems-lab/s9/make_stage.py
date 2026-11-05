import os, sys
sys.path.insert(0, os.environ['DJW'] + '/stemlab/s9')
from lab import *
for s in 'r06 r22 b0'.split():
    it = load_item(s[0], s[1:]); X = it['mix']; d, v = it['e']['bd'], it['e']['m_vocal']
    o = f'{S9}/stage/{s}'; os.makedirs(o, exist_ok=True)
    for k, y in (('drums', d), ('vocals', v), ('melody', X - d - v)): sf.write(f'{o}/{k}.wav', y, SR, subtype='FLOAT')
    print(s, flush=True)
