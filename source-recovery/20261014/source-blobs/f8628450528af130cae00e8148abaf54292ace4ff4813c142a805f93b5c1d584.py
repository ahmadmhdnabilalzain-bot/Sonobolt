"""Bounded read-only search for exact existing names; no acquisition or decoding."""
import hashlib
import json
import os
from pathlib import Path
import time

ROOT=Path('/workspaces/djai-engine');started=time.monotonic();count=0;rows=[];complete=True
targets={'00_BN1-129-Eb_solo_mic.wav','01_BN1-129-Eb_solo_mic.wav'}
for base in [ROOT/'benchmarks',ROOT/'.runtime']:
    if not base.exists():continue
    for folder,directories,files in os.walk(base,followlinks=False):
        directories[:]=[d for d in directories if d not in {'cache','verification-stage','__pycache__','.git','.venv','node_modules'}
                        and not (Path(folder)/d).is_symlink()]
        for name in files:
            count+=1
            if count>100000 or time.monotonic()-started>30:
                complete=False;break
            path=Path(folder)/name
            if name in targets or ('guitar' in str(path).lower() and
                    (name.endswith('.zip') or name.startswith('audio-range-'))):
                item={'path':str(path),'bytes':path.stat().st_size,'symlink':path.is_symlink()}
                if name in targets and not item['symlink']:
                    h=hashlib.sha256()
                    with path.open('rb') as handle:
                        for block in iter(lambda:handle.read(1024*1024),b''):h.update(block)
                    item['sha256']=h.hexdigest()
                rows.append(item)
        if not complete:break
    if not complete:break
print(json.dumps({'scope':'Existing retained names/archive metadata only, no acquisition/audio decode',
    'search_complete_within_selected_roots':complete,'files_seen':count,'matches':rows,
    'elapsed_seconds':time.monotonic()-started},sort_keys=True))
