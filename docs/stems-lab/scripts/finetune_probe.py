"""Plan input only, NOT training: time N optimizer steps of a drums-head-only fine-tune on CPU and count parameters.
Backbone frozen; drums head trainable; loss L1 on waveform (the MSST multi-STFT term omitted for the timing of the head path).
usage: -I finetune_probe.py [--steps 2] [--chunk 264600] Uses random noise as input: measures cost, teaches nothing, saves nothing."""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'code'))
import torch, yaml
from einops import rearrange, pack, unpack
ap = argparse.ArgumentParser(); ap.add_argument('--steps', type=int, default=2); ap.add_argument('--chunk', type=int, default=264600); ap.add_argument('--threads', type=int, default=6)
a = ap.parse_args(); torch.set_num_threads(a.threads); torch.set_num_interop_threads(1)
from models.bs_roformer.bs_roformer import BSRoformer
class L(yaml.SafeLoader): pass
L.add_constructor('tag:yaml.org,2002:python/tuple', lambda l, n: tuple(l.construct_sequence(n)))
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'weights', 'mega53')
cfg = yaml.load(open(os.path.join(root, 'mvsep_mega_model_bs_roformer_53_stems.yaml'), encoding='utf8'), Loader=L)
names = list(cfg['training']['instruments']); i = names.index('drums')
sd = torch.load(os.path.join(root, 'mvsep_mega_model_bs_roformer_53_stems_v1.ckpt'), map_location='cpu', weights_only=True, mmap=True)
sd = {(k.replace(f'mask_estimators.{i}.', 'mask_estimators.0.')): v for k, v in sd.items() if not k.startswith('mask_estimators.') or k.startswith(f'mask_estimators.{i}.')}
mc = dict(cfg['model']); mc['num_stems'] = 1
m = BSRoformer(**mc); print(m.load_state_dict(sd, strict=True)); m.float().eval()
for n, p in m.named_parameters(): p.requires_grad = n.startswith('mask_estimators.')
count = lambda it: sum(p.numel() for p in it)
print('params backbone', count(p for n, p in m.named_parameters() if not n.startswith('mask_estimators.')), 'head', count(m.mask_estimators.parameters()))
opt = torch.optim.Adam([p for p in m.parameters() if p.requires_grad], lr=1e-4)
x = torch.randn(1, 2, a.chunk) * .1; tgt = torch.randn(1, 2, a.chunk) * .05; win = m.stft_window_fn(device='cpu')
def backbone(au):
    S = torch.view_as_real(torch.stft(au[0], **m.stft_kwargs, window=win, return_complex=True)); S = rearrange(S[None], 'b s f t c -> b (f s) t c')
    z = m.band_split(rearrange(S, 'b f t c -> b t (f c)'))
    for tt, ff in m.layers:
        z = rearrange(z, 'b t f d -> b f t d'); z, ps = pack([z], '* t d'); z = tt(z); z, = unpack(z, ps, '* t d')
        z = rearrange(z, 'b f t d -> b t f d'); z, ps = pack([z], '* f d'); z = ff(z); z, = unpack(z, ps, '* f d')
    return m.final_norm(z), S
t = []
for s in range(a.steps):
    t0 = time.perf_counter()
    with torch.no_grad(): z, S = backbone(x)
    t1 = time.perf_counter()
    mask = torch.view_as_complex(rearrange(m.mask_estimators[0](z), 'b t (f c) -> b f t c', c=2))
    y = rearrange(torch.view_as_complex(S) * mask, 'b (f s) t -> (b s) f t', s=2)
    w = torch.istft(y, **m.stft_kwargs, window=win, return_complex=False, length=a.chunk)
    loss = (w - tgt[0]).abs().mean(); opt.zero_grad(); loss.backward(); opt.step()
    t.append(dict(backbone_s=round(t1 - t0, 2), head_step_s=round(time.perf_counter() - t1, 2)))
print(json.dumps(dict(chunk_s=a.chunk / 44100, threads=a.threads, steps=t)))
