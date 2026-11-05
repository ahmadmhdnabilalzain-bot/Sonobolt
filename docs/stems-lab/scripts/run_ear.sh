. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; cd "$DJ/stemlab"
M="weights/mega53/mega9.safetensors weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"; Bm="weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt weights/bsr4/config_bs_roformer_384_8_2_485100.yaml"; P9=vocal,bass,guitar,piano,keys,synth,strings,accordion,organ
for k in known mvsep bsr4; do "$PY" -I scripts/mega_sep.py $M out/build/ear/$k.wav out/build/ear/m_$k --keep $P9 --chunk 441000 2>&1 | grep -E 'Error|Traceback'; done
for k in known mvsep sub; do "$PY" -I scripts/mega_sep.py $Bm out/build/ear/$k.wav out/build/ear/b_$k --keep vocals 2>&1 | grep -E 'Error|Traceback'; done
echo DONE_EAR
