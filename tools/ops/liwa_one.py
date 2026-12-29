import sys,time,json,traceback
from pathlib import Path
from djai.lean import groove_build
n=sys.argv[1]; root=Path(sys.argv[2])
t=time.time()
try:
    r=groove_build.build_song(root/'song'/f'S{n}.mp3', root/'stems'/f'S{n}', root/'out'/f'S{n}', deck=True, sections=True, listen=False)
    print('built',n,r.get('status'),str(r.get('reason'))[:120],'s',round(time.time()-t),flush=True)
except BaseException as e:
    traceback.print_exc(); print('FAILED',n,type(e).__name__,str(e)[:200],flush=True); sys.exit(1)
