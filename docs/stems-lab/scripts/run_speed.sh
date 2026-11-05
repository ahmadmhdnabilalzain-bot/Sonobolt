. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; cd "$DJ/stemlab"
P9=vocal,bass,guitar,piano,keys,synth,strings,accordion,organ
M="weights/mega53/mega9.safetensors weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
r() { t=$1; shift; "$PY" -I scripts/mega_sep.py $M out/w19.wav out/build/sp_$t --keep $P9 --nopad "$@" 2>&1 | grep --line-buffered -E '^\{|Error|Traceback'; echo FIN_$t; }
r c882o2 --chunk 882000 --overlap 2
r c441o2 --chunk 441000 --overlap 2
r c441o1.33 --chunk 441000 --overlap 1.33
r c264o2 --chunk 264600 --overlap 2
r c441o2q --chunk 441000 --overlap 2 --quant
echo DONE_SPEED
