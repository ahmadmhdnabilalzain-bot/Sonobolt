cd /c/Users/Opera/Projects/DJAI-lean/stemlab/s9
until grep -q FIN_1 q1.log; do ping -n 11 127.0.0.1 > /dev/null; done
for p in $(ps -ef | grep "q1.sh" | grep -v grep | awk '{print $2}'); do kill $p; done
powershell -NoProfile -c "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ?{\$_.CommandLine -match 's9/bench/'} | %{Stop-Process -Id \$_.ProcessId -Force}"
echo DONE_Q1 >> q1.log
