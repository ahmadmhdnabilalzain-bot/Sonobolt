. /c/Users/Opera/Projects/DJAI-lean/env.sh; export DJW=C:/Users/Opera/Projects/DJAI-lean OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; cd "$DJ/stemlab"
P9=vocal,bass,guitar,piano,keys,synth,strings,accordion,organ
M="weights/mega53/mega9.safetensors weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
Bm="weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt weights/bsr4/config_bs_roformer_384_8_2_485100.yaml"
for i in 0 1 2 3; do mix=$DJ/work/out/stc_bench/song$i/mix.wav
"$PY" s9/infer.py $Bm $mix s9/bench/b0_$i --keep drums,bass,other,vocals --threads 6 2>&1 | tail -1
"$PY" s9/infer.py $M $mix s9/bench/m0_$i --keep $P9 --chunk 441000 --threads 6 2>&1 | tail -1
echo FIN_$i
done; echo DONE_Q1
