. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; cd "$DJ/stemlab"
M="weights/mega53/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
for n in 19 06 22; do "$PY" -I scripts/mega_sep.py $M out/w$n.wav out/build/a53_$n --nopad --chunk 882000 --threads 6 2>&1 | grep -E '^(load|chunk|\{)|Error|Traceback|error'; echo FIN_$n; done
echo DONE_ALL53
