DJ=/c/Users/Opera/Projects/DJAI-lean; PY=$DJ/.venv/Scripts/python.exe; S=$DJ/stemlab/s10; F=$DJ/stemlab/s9/final
export OMP_NUM_THREADS=7 MKL_NUM_THREADS=7 PYTHONUTF8=1
cd $S
until grep -q DONE_Q1 q1.log; do ping -n 31 127.0.0.1 >/dev/null; done
for m in scnetxl bsconf; do
 for it in 30 26 25; do "$PY" -I infer2.py $m $F/w$it.wav $S/out/$m/$it --threads 7 2>&1 | tail -1; done
 for k in 0 1; do "$PY" -I infer2.py $m $S/bench/song$k/mix.wav $S/out/$m/b$k --threads 7 2>&1 | tail -1; done
 echo FIN_$m
done; echo DONE_Q2
