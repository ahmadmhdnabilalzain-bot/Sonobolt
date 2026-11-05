"""Mega53 BS-Roformer, CPU-friendly: backbone once, each needed head one at a time, mmap weights, disk-backed result.
usage: -I mega_sep.py CKPT YAML IN.wav OUTDIR --keep a,b,c|all [--chunk N] [--overlap 2] [--threads 6] [--nopad]
Outputs float32 WAV per head + timing.json. Same overlap-add as ZFTurbo MSST demix()."""
import argparse, copy, ctypes, ctypes.wintypes as W, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'code'))
import numpy as np, soundfile as sf, torch, yaml
from einops import rearrange, pack, unpack
ap = argparse.ArgumentParser()
for a in ('ckpt', 'cfg', 'inp', 'out'): ap.add_argument(a)
ap.add_argument('--keep', default='all'); ap.add_argument('--chunk', type=int, default=0); ap.add_argument('--overlap', type=float, default=2.0)
ap.add_argument('--threads', type=int, default=6); ap.add_argument('--nopad', action='store_true'); ap.add_argument('--quant', action='store_true')
a = ap.parse_args()
torch.set_num_threads(a.threads); torch.set_num_interop_threads(1); torch.set_flush_denormal(True)
from models.bs_roformer.bs_roformer import BSRoformer
class L(yaml.SafeLoader): pass
L.add_constructor('tag:yaml.org,2002:python/tuple', lambda l, n: tuple(l.construct_sequence(n)))
cfg = yaml.load(open(a.cfg, encoding='utf8'), Loader=L)
all_names = list(cfg['training']['instruments']); keep = all_names if a.keep == 'all' else a.keep.split(',')
idx = [all_names.index(k) for k in keep]
t0 = time.perf_counter()
IS_SCNET = 'sources' in cfg['model']
if IS_SCNET:
    from models.scnet import SCNet
    model = SCNet(**cfg['model'])
    print('load', model.load_state_dict(torch.load(a.ckpt, map_location='cpu', weights_only=True), strict=True)); model.eval()
else:
    mc = dict(cfg['model']); mc['num_stems'] = len(keep)
    model = BSRoformer(**mc)
    if a.ckpt.endswith('.safetensors'):
        from safetensors.torch import load_file
        sd = load_file(a.ckpt)  # already holds only the kept heads, in --keep order
    else:
        sd = torch.load(a.ckpt, map_location='cpu', weights_only=True, mmap=True)
        remap = {f'mask_estimators.{i}.': f'mask_estimators.{j}.' for j, i in enumerate(idx)}
        out = {}
        for k, v in sd.items():
            if k.startswith('mask_estimators.'):
                p = '.'.join(k.split('.')[:2]) + '.'
                if p in remap: out[remap[p] + k[len(p):]] = v
            else: out[k] = v
        sd = out
    print('load', model.load_state_dict(sd, strict=True, assign=True)); del sd; model.eval()
    for name, ch in model.named_children():  # checkpoint is half precision; heads widen to float32 only while used
        if name != 'mask_estimators': ch.float()
if a.quant:
    for h in model.mask_estimators: h.float()
    model = torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)
t_load = time.perf_counter() - t0

@torch.inference_mode()
def forward_heads(m, audio, sink):
    """audio [2,T]; calls sink(head_index, stem[2,T]). Mirrors BSRoformer.forward without stacking every head's mask."""
    if IS_SCNET:
        y = m(audio[None])[0]
        for j, i_ in enumerate(idx): sink(j, y[i_])
        return
    T = audio.shape[-1]; win = m.stft_window_fn(device='cpu')
    S = torch.view_as_real(torch.stft(audio, **m.stft_kwargs, window=win, return_complex=True))  # s f t c
    S = rearrange(S[None], 'b s f t c -> b (f s) t c')
    x = m.band_split(rearrange(S, 'b f t c -> b t (f c)'))
    for tt, ff in m.layers:
        x = rearrange(x, 'b t f d -> b f t d'); x, ps = pack([x], '* t d'); x = tt(x); x, = unpack(x, ps, '* t d')
        x = rearrange(x, 'b f t d -> b t f d'); x, ps = pack([x], '* f d'); x = ff(x); x, = unpack(x, ps, '* f d')
    x = m.final_norm(x); Sc = torch.view_as_complex(S)
    for j, head in enumerate(m.mask_estimators):
        mask = torch.view_as_complex(rearrange((head if a.quant else copy.deepcopy(head).float())(x), 'b t (f c) -> b f t c', c=2))
        y = rearrange(Sc * mask, 'b (f s) t -> (b s) f t', s=m.audio_channels)
        if m.zero_dc: y[:, 0] = 0.
        sink(j, torch.istft(y, **m.stft_kwargs, window=win, return_complex=False, length=T))

x, sr = sf.read(a.inp, dtype='float32', always_2d=True); assert sr == 44100, sr
x = torch.from_numpy(x.T.copy()); n = x.shape[1]
C = a.chunk or cfg['audio']['chunk_size']; step = int(C / a.overlap); fade = C // 10; border = C - step
pad = n > 2 * border and border > 0 and not a.nopad
if pad: x = torch.nn.functional.pad(x, (border, border), mode='reflect')
N = x.shape[1]; os.makedirs(a.out, exist_ok=True)
tmp = os.path.join(a.out, '_res.dat')
res = np.memmap(tmp, 'float32', 'w+', shape=(len(keep), 2, N))  # ponytail: disk-backed so many heads don't squeeze the render
cnt = np.zeros(N, 'float32')
win = np.ones(C, 'float32'); win[:fade] = np.linspace(0, 1, fade); win[-fade:] = np.linspace(1, 0, fade)
i = 0; chunks = 0; t1 = time.perf_counter(); c1 = time.process_time()
while i < N:
    part = x[:, i:i + C]; L_ = part.shape[1]
    if L_ < C: part = torch.nn.functional.pad(part, (0, C - L_), mode='reflect' if L_ > C // 2 + 1 else 'constant')
    w = win.copy()
    if i == 0: w[:fade] = 1
    if i + step >= N: w[-fade:] = 1
    def sink(j, y): res[j, :, i:i + L_] += y[:, :L_].numpy() * w[:L_]
    forward_heads(model, part, sink); cnt[i:i + L_] += w[:L_]
    i += step; chunks += 1
    print(f'chunk {chunks} {time.perf_counter() - t1:.0f}s', flush=True)
wall = time.perf_counter() - t1; cpu = time.process_time() - c1
for j, k in enumerate(keep):
    s = res[j] / cnt
    if pad: s = s[..., border:-border]
    sf.write(os.path.join(a.out, k + '.wav'), s.T, sr, subtype='FLOAT')
del res; os.remove(tmp)
class PMC(ctypes.Structure):
    _fields_ = [('cb', W.DWORD), ('PageFaultCount', W.DWORD)] + [(q, ctypes.c_size_t) for q in ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]
p = PMC(); p.cb = ctypes.sizeof(p); k32 = ctypes.windll.kernel32; k32.GetCurrentProcess.restype = W.HANDLE
ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.POINTER(PMC), W.DWORD]; ctypes.windll.psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(p), p.cb)
rec = dict(input=a.inp, seconds=n / sr, heads=len(keep), chunk=C, chunks=chunks, overlap=a.overlap, threads=a.threads, load_s=t_load, infer_wall_s=wall, infer_cpu_s=cpu,
           wall_s_per_audio_min=wall / (n / sr) * 60, cpu_s_per_audio_min=cpu / (n / sr) * 60, peak_ws_gb=p.PeakWorkingSetSize / 2**30, peak_commit_gb=p.PeakPagefileUsage / 2**30)
print(json.dumps(rec)); json.dump(rec, open(os.path.join(a.out, 'timing.json'), 'w'), indent=1)
