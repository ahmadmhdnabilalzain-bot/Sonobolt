. /c/Users/Opera/Projects/DJAI-lean/env.sh; cd "$DJ/stemlab"
export OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
load() { powershell -NoProfile -c "'load%=' + (Get-CimInstance Win32_Processor).LoadPercentage + ' availMB=' + (Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).AvailableMBytes"; }
SW="weights/sw/BS-Roformer-SW.ckpt weights/sw/BS-Roformer-SW.yaml"
for x in 06:170 19:175 22:190; do n=${x%:*}; s=${x#*:}; "$PY" scripts/cut.py "$DJ/work/inputs/$n.mp3" $s 60 out/w$n.wav; done
for n in 06 19 22; do load; "$PY" scripts/ht.py out/w$n.wav out/ht_$n 2>&1 | grep -v Warn | tail -1; done
for n in 06 19 22; do load; "$PY" -I scripts/sep_bsr.py $SW out/w$n.wav out/sw_$n --nopad 2>&1 | grep -E '^(chunk|load|\{)|Error|Traceback'; load; done
echo DONE_SW
