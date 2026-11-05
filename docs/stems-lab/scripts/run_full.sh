. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; cd "$DJ/stemlab"
until grep -q DONE_CH out/build/run_ch.log; do ping -n 11 127.0.0.1 > /dev/null; done
P9=vocal,bass,guitar,piano,keys,synth,strings,accordion,organ
M="weights/mega53/mega9.safetensors weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
for n in 19 06; do
ffmpeg -v error -y -i "$DJ/work/inputs/$n.mp3" -ac 2 -ar 44100 -c:a pcm_f32le out/build/full_$n.wav
"$PY" -I scripts/mega_sep.py $M out/build/full_$n.wav out/build/fullm_$n --keep $P9 --chunk 441000 --overlap 2 2>&1 | grep --line-buffered -E '^\{|Error|Traceback'; echo FIN_fullm_$n
done; echo DONE_FULL
