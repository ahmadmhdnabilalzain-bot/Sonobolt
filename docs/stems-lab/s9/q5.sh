. /c/Users/Opera/Projects/DJAI-lean/env.sh; export DJW=C:/Users/Opera/Projects/DJAI-lean OMP_NUM_THREADS=7 MKL_NUM_THREADS=7; export PYTHONPATH=$DJ/stemcheck/src; cd "$DJ/stemlab"
Mv="weights/mega53/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
Bm="weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt weights/bsr4/config_bs_roformer_384_8_2_485100.yaml"
for n in 26 28 14 18 07 30 05 25; do
 "$PY" s9/infer.py $Bm s9/final/w$n.wav s9/final/b0_$n --keep drums,bass,other,vocals --threads 7 2>&1 | tail -1
 "$PY" s9/infer.py $Mv s9/final/w$n.wav s9/final/m0_$n --keep vocal,bass --chunk 441000 --threads 7 2>&1 | tail -1
 echo FIN_$n
done; echo DONE_FINAL0
# one TTA run per model on two tuning windows and one bench song
for it in 22 06 b0; do
 case $it in b*) mix=$DJ/work/out/stc_bench/song${it#b}/mix.wav;; *) mix=out/w$it.wav;; esac
 "$PY" s9/infer.py $Bm $mix s9/tta/b1_$it --keep drums,bass,other,vocals --threads 7 --shift 121393 --flip --swap 2>&1 | tail -1
 "$PY" s9/infer.py $Mv $mix s9/tta/m1_$it --keep vocal,bass --chunk 441000 --threads 7 --shift 110339 --flip --swap 2>&1 | tail -1
 echo FIN_T_$it
done; echo DONE_TTA
Mv="weights/mega53/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt weights/mega53/mvsep_mega_model_bs_roformer_53_stems.yaml"
Bm="weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt weights/bsr4/config_bs_roformer_384_8_2_485100.yaml"
"$PY" s9/make_stage.py
for it in r22 r06 b0; do
 "$PY" s9/infer.py $Bm s9/stage/$it/drums.wav s9/casc/$it/d_b --keep drums,bass,other,vocals --threads 7 2>&1 | tail -1
 "$PY" s9/infer.py $Mv s9/stage/$it/vocals.wav s9/casc/$it/v_m --keep vocal --chunk 441000 --threads 7 2>&1 | tail -1
 "$PY" s9/infer.py $Mv s9/stage/$it/melody.wav s9/casc/$it/m_m --keep vocal --chunk 441000 --threads 7 2>&1 | tail -1
 echo FIN_C_$it
done; echo DONE_CASC
for it in 07 30 26 25; do
 "$PY" s9/infer.py $Bm s9/final/stems_$it/drums.wav s9/casc/f$it/d_b --keep drums,bass,other,vocals --threads 7 2>&1 | tail -1
 "$PY" s9/infer.py $Mv s9/final/stems_$it/vocals.wav s9/casc/f$it/v_m --keep vocal --chunk 441000 --threads 7 2>&1 | tail -1
 "$PY" s9/infer.py $Mv s9/final/stems_$it/melody.wav s9/casc/f$it/m_m --keep vocal --chunk 441000 --threads 7 2>&1 | tail -1
 echo FIN_C_f$it
done; echo DONE_CASC2
export PYTHONPATH="$DJ/stemsl/src"
"$PY" s9/verify_module.py 2>&1 | tail -6; echo DONE_VERIFY
