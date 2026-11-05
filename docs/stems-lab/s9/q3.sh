. /c/Users/Opera/Projects/DJAI-lean/env.sh; export DJW=C:/Users/Opera/Projects/DJAI-lean OMP_NUM_THREADS=6 MKL_NUM_THREADS=6; export PYTHONPATH=$DJ/stemcheck/src; cd "$DJ/stemlab"
until grep -q DONE_Q1 s9/q1.log; do ping -n 21 127.0.0.1 > /dev/null; done
P9=vocal,bass,guitar,piano,keys,synth,strings,accordion,organ
M="weights/mega53/mega9.safetensors weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
Mv="weights/mega53/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
Bm="weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt weights/bsr4/config_bs_roformer_384_8_2_485100.yaml"
# one TTA run per model: flip + swap + a grid shifted by a quarter chunk plus an odd offset
for it in 06 19 22 b0; do
 case $it in b*) mix=$DJ/work/out/stc_bench/song${it#b}/mix.wav;; *) mix=out/w$it.wav;; esac
 "$PY" s9/infer.py $Bm $mix s9/tta/b1_$it --keep drums,bass,other,vocals --threads 6 --shift 121393 --flip --swap 2>&1 | tail -1
 "$PY" s9/infer.py $M $mix s9/tta/m1_$it --keep $P9 --chunk 441000 --threads 6 --shift 110339 --flip --swap 2>&1 | tail -1
 echo FIN_T_$it
done; echo DONE_TTA
"$PY" s9/make_stage.py
# second pass: drums through BS-Roformer, vocals and melody through the Mega53 vocal head
for it in r06 r19 r22 b0 c19; do
 "$PY" s9/infer.py $Bm s9/stage/$it/drums.wav s9/casc/$it/d_b --keep drums,bass,other,vocals --threads 6 2>&1 | tail -1
 "$PY" s9/infer.py $Mv s9/stage/$it/vocals.wav s9/casc/$it/v_m --keep vocal --chunk 441000 --threads 6 2>&1 | tail -1
 "$PY" s9/infer.py $Mv s9/stage/$it/melody.wav s9/casc/$it/m_m --keep vocal --chunk 441000 --threads 6 2>&1 | tail -1
 echo FIN_C_$it
done; echo DONE_Q3
