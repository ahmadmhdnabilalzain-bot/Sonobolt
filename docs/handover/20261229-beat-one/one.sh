#!/bin/bash
# one.sh N : build song N with the new engine, then its sheet. Numbers only on stdout.
W=${W:?set W to the work folder}; N=$1; cd $W
/opt/djai/bin/python run.py build new $N out/new-$N > new-$N.log 2>&1
grep '^{' new-$N.log | tail -1
PYTHONPATH=$W/new/src OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1 /opt/djai/bin/python -m djai.lean.song_check out/new-$N --out sheets/$N --intro-only > sheet-$N.log 2>&1
S=$(ls sheets/$N/song-*.txt | tail -1); wc -l < $S
grep -E "song_beat_one|count_place|  beat_one|first_beat|switch_timing|lines_on_beat" $S | cut -c1-260
echo "faults: $(grep -c -w -i 'fault' $S)"; grep -w "fault\|FAULT" $S | cut -c1-200 | head -12
