. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; cd "$DJ/stemlab"
until grep -q DONE_SPEED out/build/run_speed.log; do ping -n 6 127.0.0.1 > /dev/null; done
P9=vocal,bass,guitar,piano,keys,synth,strings,accordion,organ
M="weights/mega53/mega9.safetensors weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
Bm="weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt weights/bsr4/config_bs_roformer_384_8_2_485100.yaml"
for n in 06 19 22; do
"$PY" -I scripts/mega_sep.py $M out/build/ch_$n/mix.wav out/build/chm_$n --keep $P9 --nopad --chunk 441000 --overlap 2 2>&1 | grep --line-buffered -E '^\{|Error|Traceback'; echo FIN_chm_$n
"$PY" -I scripts/mega_sep.py $Bm out/build/ch_$n/mix.wav out/build/chb_$n --keep drums,vocals --nopad 2>&1 | grep --line-buffered -E '^\{|Error|Traceback'; echo FIN_chb_$n
done; echo DONE_CH
