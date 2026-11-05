. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 MODEL_PATH=weights/spleeter; cd "$DJ/stemlab"
touch weights/spleeter/4stems/.probe
unset PYTHONPATH
for n in 06 19 22; do .venv/Scripts/python.exe -I scripts/spl_sep.py out/w$n.wav out/build/spl_$n 2>&1 | grep --line-buffered -E '^\{|Error|Traceback'; echo FIN_spl_$n; done
echo DONE_SPL
