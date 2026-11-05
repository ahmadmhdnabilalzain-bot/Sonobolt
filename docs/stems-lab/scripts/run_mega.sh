. /c/Users/Opera/Projects/DJAI-lean/env.sh; cd "$DJ/stemlab"
until grep -q DONE_SW out/run_all.log; do ping -n 16 127.0.0.1 > /dev/null; done
M="weights/mega53/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
load() { powershell -NoProfile -c "'load%=' + (Get-CimInstance Win32_Processor).LoadPercentage + ' availMB=' + (Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).AvailableMBytes"; }
for n in 06 19 22; do load; "$PY" -I scripts/sep_bsr.py $M out/w$n.wav out/mega_$n --nopad --chunk 882000 --keep vocal,drums,bass,guitar,piano 2>&1 | grep -E '^(load|\{)|Error|Traceback'; "$PY" -I scripts/post.py mega out/mega_$n out/w$n.wav; load; done
echo DONE_MEGA
