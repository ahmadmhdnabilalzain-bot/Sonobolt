# gate.sh <checkout> <tag> <threads> <store numbers...>: build each from zero, then the sheet
S=/tmp/claude-0/s/822131977688/scratchpad; L=$S/liwa; V=$L/survey; W=$S/$1; T=$2; export PYTHONPATH=$W/src OMP_NUM_THREADS=$3 HF_HUB_OFFLINE=1; shift 3
R=repos/ahmadmhdnabilalzain-bot/Sonobolt
for n in "$@"; do G=$V/g_$T; mkdir -p $G/song $G/stems/S$n $G/out $G/sheets; cd $G
 his=$(python3 -c "import json;print('%02d'%int(json.load(open('$L/rev.json'))['$n']))"); cp $L/in/$his.mp3 song/S$n.mp3
 a=$(grep "batch__$n-song" $L/splits.tsv | cut -f1); gh api -H "Accept: application/octet-stream" $R/releases/assets/$a > z$n.zip && unzip -qjo z$n.zip -d stems/S$n; rm -f z$n.zip
 /opt/djai/bin/python -W ignore $V/one.py $n $G > log_$n.txt 2>&1; tail -1 log_$n.txt | cut -c1-220
 echo "sha $n $(sha256sum out/S$n/*.mp3 | cut -c1-12)"
 /opt/djai/bin/python -W ignore -m djai.lean.song_check out/S$n --intro-only --out sheets/S$n > slog_$n.txt 2>&1; grep -hE '^SONG|\[fault\]' sheets/S$n/*.txt | cut -c1-220
done; echo DONE
