. /c/Users/Opera/Projects/DJAI-lean/env.sh; cd $DJ/stemlab/s9; export PYTHONPATH=$DJ/stemcheck/src OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
until [ "$(grep -c ' real ' g1.log)" -ge 11 ]; do ping -n 11 127.0.0.1 >/dev/null; done
"$PY" lab.py vblend:w=0.25 vblend:w=0.5 tonal:depth=1 tonal:depth=0.5 tonal:mel=0,depth=0.5 tonal:beta=2,depth=1 deecho deecho:db=20 --items r06,r19,r22,c06,c19,c22 > g2.log 2>&1
echo DONE_G2 >> g2.log
