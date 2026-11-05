"""One-process BS-Roformer inference. Peak RAM read via Win32. No MP3 in, PCM in; WAV out.
usage: -I sep_bsr.py CKPT YAML IN.wav OUTDIR [--overlap 2] [--keep a,b,c] [--start S --dur D]"""
import argparse, ctypes, ctypes.wintypes as W, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'code'))
import numpy as np, soundfile as sf, torch, yaml

class PMC(ctypes.Structure):
    _fields_ = [('cb', W.DWORD), ('PageFaultCount', W.DWORD)] + [(n, ctypes.c_size_t) for n in (
        'PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage',
        'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]
def mem():
    p = PMC(); p.cb = ctypes.sizeof(p)
    k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = W.HANDLE
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.POINTER(PMC), W.DWORD]
    ctypes.windll.psapi.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
    return {'peak_ws_gb': p.PeakWorkingSetSize / 2**30, 'peak_commit_gb': p.PeakPagefileUsage / 2**30}

ap = argparse.ArgumentParser()
for a in ('ckpt', 'cfg', 'inp', 'out'): ap.add_argument(a)
ap.add_argument('--overlap', type=int, default=2); ap.add_argument('--keep', default='')
ap.add_argument('--chunk', type=int, default=0); ap.add_argument('--threads', type=int, default=8); ap.add_argument('--nopad', action='store_true')
a = ap.parse_args()
torch.set_num_threads(a.threads); torch.set_num_interop_threads(1)

class L(yaml.SafeLoader): pass
L.add_constructor('tag:yaml.org,2002:python/tuple', lambda l, n: tuple(l.construct_sequence(n)))
cfg = yaml.load(open(a.cfg, encoding='utf8'), Loader=L)
from models.bs_roformer.bs_roformer import BSRoformer
mc = {k: v for k, v in cfg['model'].items()}
for k in ('attn_dropout', 'ff_dropout'): mc[k] = 0.0
names = list(cfg['training']['instruments'])
t0 = time.perf_counter()
model = BSRoformer(**mc)
sd = torch.load(a.ckpt, map_location='cpu', weights_only=True)
sd = sd.get('state_dict', sd) if isinstance(sd, dict) and 'state' not in sd else sd
print('load', model.load_state_dict(sd, strict=False))
del sd
if a.keep:  # ponytail: drop unused heads (Mega53 has 53) to save RAM/time; output unchanged for kept stems.
    keep = a.keep.split(',')
    idx = [names.index(k) for k in keep]
    model.mask_estimators = torch.nn.ModuleList([model.mask_estimators[i] for i in idx])
    model.num_stems = len(idx); names = keep
model.eval()
t_load = time.perf_counter() - t0

x, sr = sf.read(a.inp, dtype='float32', always_2d=True); assert sr == cfg['audio']['sample_rate'], sr
x = torch.from_numpy(x.T)
n = x.shape[1]; C = a.chunk or cfg['audio']['chunk_size']; step = C // a.overlap; fade = C // 10; border = C - step
# Same scheme as ZFTurbo MSST utils/model_utils.py demix(): reflect pad, linear-fade overlap-add.
pad = n > 2 * border and border > 0 and not a.nopad
if pad: x = torch.nn.functional.pad(x, (border, border), mode='reflect')
N = x.shape[1]
win = torch.ones(C); win[:fade] = torch.linspace(0, 1, fade); win[-fade:] = torch.linspace(1, 0, fade)
res = torch.zeros(len(names), 2, N); cnt = torch.zeros(len(names), 2, N)
i = 0; t1 = time.perf_counter(); c1 = time.process_time(); chunks = 0
with torch.inference_mode():
    while i < N:
        part = x[:, i:i + C]; L_ = part.shape[1]
        if L_ < C:
            part = torch.nn.functional.pad(part, (0, C - L_), mode='reflect' if L_ > C // 2 + 1 else 'constant')
        y = model(part[None])[0]
        if y.ndim == 2: y = y[None]
        w = win.clone()
        if i == 0: w[:fade] = 1
        if i + step >= N: w[-fade:] = 1
        res[..., i:i + L_] += y[..., :L_] * w[:L_]; cnt[..., i:i + L_] += w[:L_]
        i += step; chunks += 1
        if chunks % 5 == 0: print(f'chunk {chunks} {i/44100:.0f}s {time.perf_counter()-t1:.0f}s', flush=True)
res = (res / cnt).numpy()
if pad: res = res[..., border:-border]
wall = time.perf_counter() - t1; cpu = time.process_time() - c1
os.makedirs(a.out, exist_ok=True)
for k, s in zip(names, res): sf.write(os.path.join(a.out, k + '.wav'), s.T, sr, subtype='FLOAT')
rec = dict(input=a.inp, seconds=n / sr, chunks=chunks, overlap=a.overlap, threads=a.threads, load_s=t_load, infer_wall_s=wall, infer_cpu_s=cpu,
           wall_s_per_audio_min=wall / (n / sr) * 60, cpu_s_per_audio_min=cpu / (n / sr) * 60, **mem())
print(json.dumps(rec)); json.dump(rec, open(os.path.join(a.out, 'timing.json'), 'w'), indent=1)
