. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; cd "$DJ/stemlab"
until grep -q DONE_ALL53 out/build/run_all53.log; do ping -n 11 127.0.0.1 > /dev/null; done
B="weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt weights/bsr4/config_bs_roformer_384_8_2_485100.yaml"
S="weights/scnetxl/model_scnet_ep_36_sdr_10.0891.ckpt weights/scnetxl/config_musdb18_scnet_xl_more_wide_v5.yaml"
for n in 06 19 22; do "$PY" -I scripts/mega_sep.py $B out/w$n.wav out/build/bsr4_$n --threads 6 --keep drums,bass,other,vocals --nopad 2>&1 | grep --line-buffered -E '^(load|\{)|Error|Traceback|error'; echo FIN_bsr4_$n; done
for n in 06 19 22; do "$PY" -I scripts/mega_sep.py $S out/w$n.wav out/build/scnet_$n --threads 6 --keep drums,bass,other,vocals --nopad 2>&1 | grep --line-buffered -E '^(load|\{)|Error|Traceback|error'; echo FIN_scnet_$n; done
echo DONE_CANDS
