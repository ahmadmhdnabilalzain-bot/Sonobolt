"""Spleeter 4stems inference in the separate venv. usage: spl_sep.py IN.wav OUTDIR [--mwf]  (env MODEL_PATH=weights/spleeter)"""
import ctypes, ctypes.wintypes as W, json, os, sys, time
os.environ['CUDA_VISIBLE_DEVICES'] = ''
os.environ.setdefault('TF_NUM_INTRAOP_THREADS', '6'); os.environ.setdefault('TF_NUM_INTEROP_THREADS', '1'); os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
import numpy as np, soundfile as sf
from spleeter.separator import Separator
inp, out = sys.argv[1:3]; mwf = '--mwf' in sys.argv
x, sr = sf.read(inp, dtype='float32', always_2d=True); assert sr == 44100
t0 = time.perf_counter(); c0 = time.process_time()
sep = Separator('spleeter:4stems', multiprocess=False, MWF=mwf)
y = sep.separate(x)
wall = time.perf_counter() - t0; cpu = time.process_time() - c0
os.makedirs(out, exist_ok=True)
for k, v in y.items():
    v = v[:len(x)]; v = np.pad(v, ((0, len(x) - len(v)), (0, 0)))
    sf.write(f'{out}/{k}.wav', v, sr, subtype='FLOAT')
class PMC(ctypes.Structure):
    _fields_ = [('cb', W.DWORD), ('PageFaultCount', W.DWORD)] + [(q, ctypes.c_size_t) for q in ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]
p = PMC(); p.cb = ctypes.sizeof(p); k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = W.HANDLE
ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.POINTER(PMC), W.DWORD]; ctypes.windll.psapi.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
rec = dict(input=inp, seconds=len(x) / sr, mwf=mwf, wall_s_including_load=wall, cpu_s=cpu, wall_s_per_audio_min=wall / (len(x) / sr) * 60, peak_ws_gb=p.PeakWorkingSetSize / 2**30, peak_commit_gb=p.PeakPagefileUsage / 2**30)
print(json.dumps(rec)); json.dump(rec, open(f'{out}/timing.json', 'w'), indent=1)
