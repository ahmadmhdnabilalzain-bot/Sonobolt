"""BS-Roformer inference with test-time augmentation; backbone once, heads one at a time; float32 WAVs per head.
usage: infer.py CKPT YAML IN.wav OUTDIR --keep a,b,c [--chunk N] [--overlap 2] [--shift SAMPLES] [--flip] [--swap] [--threads 8]
--shift moves the chunk and STFT grid (reflect pad before, cut after); --flip runs on -x and negates; --swap runs L/R swapped and swaps back."""
import argparse, copy, json, os, sys, time
sys.path.insert(0, os.environ['DJW'] + '/stemlab/code')
import numpy as np, soundfile as sf, torch, yaml
from einops import rearrange, pack, unpack
ap = argparse.ArgumentParser()
for a in ('ckpt', 'cfg', 'inp', 'out'): ap.add_argument(a)
ap.add_argument('--keep', default='all'); ap.add_argument('--chunk', type=int, default=0); ap.add_argument('--overlap', type=float, default=2.0)
ap.add_argument('--threads', type=int, default=8); ap.add_argument('--shift', type=int, default=0); ap.add_argument('--flip', action='store_true'); ap.add_argument('--swap', action='store_true')
a = ap.parse_args()
torch.set_num_threads(a.threads); torch.set_num_interop_threads(1); torch.set_flush_denormal(True)
from models.bs_roformer.bs_roformer import BSRoformer
class L(yaml.SafeLoader): pass
L.add_constructor('tag:yaml.org,2002:python/tuple', lambda l, n: tuple(l.construct_sequence(n)))
cfg = yaml.load(open(a.cfg, encoding='utf8'), Loader=L)
names = list(cfg['training']['instruments']); keep = names if a.keep == 'all' else a.keep.split(',')
idx = [names.index(k) for k in keep]
mc = dict(cfg['model']); mc['num_stems'] = len(keep); model = BSRoformer(**mc)
if a.ckpt.endswith('.safetensors'):
    from safetensors.torch import load_file
    sd = load_file(a.ckpt)
else:
    raw = torch.load(a.ckpt, map_location='cpu', weights_only=True, mmap=True); remap = {f'mask_estimators.{i}.': f'mask_estimators.{j}.' for j, i in enumerate(idx)}; sd = {}
    for k, v in raw.items():
        if k.startswith('mask_estimators.'):
            p = '.'.join(k.split('.')[:2]) + '.'
            if p in remap: sd[remap[p] + k[len(p):]] = v
        else: sd[k] = v
model.load_state_dict(sd, strict=True, assign=True); del sd; model.eval()
for name, ch in model.named_children():
    if name != 'mask_estimators': ch.float()
@torch.inference_mode()
def forward_heads(m, audio, sink):
    T = audio.shape[-1]; win = m.stft_window_fn(device='cpu')
    S = torch.view_as_real(torch.stft(audio, **m.stft_kwargs, window=win, return_complex=True))
    S = rearrange(S[None], 'b s f t c -> b (f s) t c')
    x = m.band_split(rearrange(S, 'b f t c -> b t (f c)'))
    for tt, ff in m.layers:
        x = rearrange(x, 'b t f d -> b f t d'); x, ps = pack([x], '* t d'); x = tt(x); x, = unpack(x, ps, '* t d')
        x = rearrange(x, 'b f t d -> b t f d'); x, ps = pack([x], '* f d'); x = ff(x); x, = unpack(x, ps, '* f d')
    x = m.final_norm(x); Sc = torch.view_as_complex(S)
    for j, head in enumerate(m.mask_estimators):
        mask = torch.view_as_complex(rearrange(copy.deepcopy(head).float()(x), 'b t (f c) -> b f t c', c=2))
        y = rearrange(Sc * mask, 'b (f s) t -> (b s) f t', s=m.audio_channels)
        if m.zero_dc: y[:, 0] = 0.
        sink(j, torch.istft(y, **m.stft_kwargs, window=win, return_complex=False, length=T))
x, sr = sf.read(a.inp, dtype='float32', always_2d=True); assert sr == 44100
x = torch.from_numpy(x.T.copy()); n = x.shape[1]
if a.flip: x = -x
if a.swap: x = x.flip(0)
if a.shift: x = torch.nn.functional.pad(x[None], (a.shift, 0), mode='reflect')[0]
C = a.chunk or cfg['audio']['chunk_size']; step = int(C / a.overlap); fade = C // 10
N = x.shape[1]; os.makedirs(a.out, exist_ok=True); tmp = os.path.join(a.out, '_res.dat')
res = np.memmap(tmp, 'float32', 'w+', shape=(len(keep), 2, N)); cnt = np.zeros(N, 'float32')
win = np.ones(C, 'float32'); win[:fade] = np.linspace(0, 1, fade); win[-fade:] = np.linspace(1, 0, fade)
i = 0; chunks = 0; t1 = time.perf_counter(); c1 = time.process_time()
while i < N:
    part = x[:, i:i + C]; L_ = part.shape[1]
    if L_ < C: part = torch.nn.functional.pad(part[None], (0, C - L_), mode='reflect' if L_ > C // 2 + 1 else 'constant')[0]
    w = win.copy()
    if i == 0: w[:fade] = 1
    if i + step >= N: w[-fade:] = 1
    def sink(j, y): res[j, :, i:i + L_] += y[:, :L_].numpy() * w[:L_]
    forward_heads(model, part, sink); cnt[i:i + L_] += w[:L_]
    i += step; chunks += 1
wall = time.perf_counter() - t1
for j, k in enumerate(keep):
    s = res[j] / cnt
    if a.shift: s = s[..., a.shift:]
    if a.swap: s = s[::-1]
    if a.flip: s = -s
    sf.write(os.path.join(a.out, k + '.wav'), s.T, sr, subtype='FLOAT')
del res; os.remove(tmp)
rec = dict(input=a.inp, seconds=n / sr, heads=len(keep), chunk=C, chunks=chunks, overlap=a.overlap, shift=a.shift, flip=a.flip, swap=a.swap, threads=a.threads, wall_s=wall, cpu_s=time.process_time() - c1, wall_s_per_audio_min=wall / (n / sr) * 60)
print(json.dumps(rec)); json.dump(rec, open(os.path.join(a.out, 'timing.json'), 'w'), indent=1)
