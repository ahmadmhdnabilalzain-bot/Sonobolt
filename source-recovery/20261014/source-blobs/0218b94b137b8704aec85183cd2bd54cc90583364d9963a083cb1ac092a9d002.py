from pathlib import Path
import sys,os,json,subprocess
root=Path('/tmp/djai-el-haraka-correction-git-20261014')
os.chdir(root)
os.environ.update(PYTHONPATH=str(root/'src'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
(root/'models').symlink_to('/workspaces/djai-engine/models',target_is_directory=True)
python='/workspaces/djai-engine/.venv/bin/python'
result=subprocess.run([python,'-B','scripts/run_guarded_check.py','--',python,'-B','-m','pytest','-q','tests/test_intro_selection.py','tests/test_intro_preparation.py','tests/test_intro_worker.py','tests/test_intro_audio.py','tests/test_quality.py','tests/test_intro_rhythm_worker.py','tests/test_analysis_obligation_queue.py','--junitxml=/tmp/djai-el-haraka-correction-focused1.xml'],check=False)
print(json.dumps({'focused_returncode':result.returncode,'git_head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()}));sys.exit(result.returncode)
