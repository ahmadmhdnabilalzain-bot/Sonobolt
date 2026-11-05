. /c/Users/Opera/Projects/DJAI-lean/env.sh; cd "$DJ/stemlab/s9"
until grep -q DONE_FULL06 q6.log; do ping -n 31 127.0.0.1 >/dev/null; done
PYTHONPATH="$DJ/stemsl/src" OMP_NUM_THREADS=2 "$PY" mk_mv.py
bash render2.sh local C:/Users/Opera/Projects/DJAI-lean/stemlab/s9/mv_local > r_local.log 2>&1
bash render2.sh mvsep C:/Users/Opera/Projects/DJAI-lean/work/mvsep > r_mvsep.log 2>&1
echo DONE_Q7
