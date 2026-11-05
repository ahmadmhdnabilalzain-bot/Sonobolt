. /c/Users/Opera/Projects/DJAI-lean/env.sh; cd "$DJ/stemlab"
until grep -q DONE_MEGA out/run_mega.log; do ping -n 16 127.0.0.1 > /dev/null; done
load() { powershell -NoProfile -c "'load%=' + (Get-CimInstance Win32_Processor).LoadPercentage + ' availMB=' + (Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).AvailableMBytes"; }
"$PY" scripts/cut.py "$DJ/work/inputs/06.mp3" 175 35 out/g06.wav   # same song, chunk grid moved by 5 s
load; "$PY" -I scripts/sep_bsr.py weights/sw/BS-Roformer-SW.ckpt weights/sw/BS-Roformer-SW.yaml out/g06.wav out/swgrid_06 --nopad 2>&1 | grep -E '^\{|Error|Traceback'; load
echo DONE_GRID
