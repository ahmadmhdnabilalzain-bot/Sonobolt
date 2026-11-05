. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; cd "$DJ/stemlab"
until grep -q FIN_fullm_19 out/build/run_full.log; do ping -n 11 127.0.0.1 > /dev/null; done
for p in $(ps -ef | grep run_full.sh | grep -v grep | grep -v run_full2 | awk '{print $2}'); do kill $p; done
powershell -NoProfile -c "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ?{\$_.CommandLine -match 'fullm_06'} | %{Stop-Process -Id \$_.ProcessId -Force}"
echo KILLED_06
B="weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt weights/bsr4/config_bs_roformer_384_8_2_485100.yaml"
"$PY" -I scripts/mega_sep.py $B out/build/full_19.wav out/build/fullb_19 --keep drums --overlap 2 2>&1 | grep --line-buffered -E '^\{|Error|Traceback'; echo DONE_FULL2
