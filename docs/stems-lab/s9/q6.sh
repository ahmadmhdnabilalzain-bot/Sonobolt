. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=7 MKL_NUM_THREADS=7; export PYTHONPATH="$DJ/stemsl/src"; cd "$DJ/stemlab"
"$PY" s9/verify_module.py 2>&1 | tail -6; echo DONE_VERIFY
"$PY" -c "
import os,time
from djai.lean import stems_local as L
S9=os.environ['DJ'].replace('/c/','C:/')+'/stemlab/s9'
t=time.time(); r=L.separate(S9+'/../out/build/full_06.wav',S9+'/full/06',{'weights_dir':S9+'/wdir','threads':7},log=print)
print('FULL06',r['seconds'],'s audio',round(r['wall_s']),'s wall',round(r['wall_s']/r['seconds']*60),'s per audio min')
" 2>&1 | tail -4; echo DONE_FULL06
