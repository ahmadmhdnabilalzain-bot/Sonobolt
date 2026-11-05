. /c/Users/Opera/Projects/DJAI-lean/env.sh; cd "$DJ/stemlab"
M="weights/mega53/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
for n in 19 06; do "$PY" -I scripts/sep_bsr.py $M out/w$n.wav out/megad_$n --nopad --chunk 882000 --keep drums,kick,snare,toms,hh,percussion,tambourine,congas 2>&1 | grep -E '^\{|Error|Traceback'; done
echo DONE_MD
