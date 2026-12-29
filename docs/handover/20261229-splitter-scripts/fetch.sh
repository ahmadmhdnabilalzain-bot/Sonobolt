#!/bin/bash
# fetch.sh NN...: the recording and the six parts of each store number. Prints numbers and sizes only.
S=$(dirname "$(readlink -f "$0")"); R=repos/ahmadmhdnabilalzain-bot/sonobolt/releases/assets
for n in "$@"; do
  mid=$(awk -F'\t' -v n="$n" '$2 ~ "^"n"-" {print $1}' $S/assets_468647562.tsv | head -1)
  zid=$(awk -F'\t' -v n="$n" '$2 ~ "^batch__"n"-.*zip$" {print $1}' $S/assets_500326857.tsv | head -1)
  [ -n "$mid" ] && [ -n "$zid" ] || { echo "$n missing"; continue; }
  mkdir -p $S/STEMS/$n $S/dl
  gh api -H "Accept: application/octet-stream" $R/$mid > $S/IN/$n.mp3 || { echo "$n recording failed"; continue; }
  gh api -H "Accept: application/octet-stream" $R/$zid > $S/dl/$n.zip || { echo "$n parts failed"; continue; }
  python3 -I $S/unzip.py $S/dl/$n.zip $S/STEMS/$n && rm $S/dl/$n.zip
  echo "$n parts=$(ls $S/STEMS/$n | wc -l) mp3=$(stat -c %s $S/IN/$n.mp3)"
done
