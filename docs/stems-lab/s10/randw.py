"""Same code, same input, only the numbers differ: the BS-Roformer class with random weights (default init, 3 seeds) against ep_17, on 20 s of a known-stem song."""
import sys, types, typing
DJ = 'C:/Users/Opera/Projects/DJAI-lean'; sys.path[:0] = [DJ + '/stemsl/src']
import numpy as np, soundfile as sf, torch, yaml
from djai.lean.bs_roformer.bs_roformer import BSRoformer
class L(yaml.SafeLoader): pass
L.add_constructor('tag:yaml.org,2002:python/tuple', lambda l, n: tuple(l.construct_sequence(n)))
c = yaml.load(open(DJ + '/stemlab/weights/bsr4/config_bs_roformer_384_8_2_485100.yaml', encoding='utf8'), Loader=L); names = list(c['training']['instruments'])
D = DJ + '/stemlab/s10/bench/song0'; n = 44100 * 11; a = 44100 * 20
x = sf.read(D + '/mix.wav', dtype='float32', always_2d=True)[0][a:a + n]; T = {h: sf.read(f'{D}/{h}.wav', dtype='float32', always_2d=True)[0][a:a + n] for h in ('drums', 'vocals')}
snr = lambda e, r: round(float(10 * np.log10((r ** 2).sum() / ((e - r) ** 2).sum())), 2)
torch.set_num_threads(7)
def run(m):
    m.float().eval()
    with torch.inference_mode(): return m(torch.from_numpy(x.T[None].copy()))[0].numpy()
for seed in (0, 1, 2):
    torch.manual_seed(seed); m = BSRoformer(**c['model']); y = run(m); print('random seed', seed, 'drums', snr(y[names.index('drums')].T, T['drums']), 'vocals', snr(y[names.index('vocals')].T, T['vocals']), flush=True); del m
m = BSRoformer(**c['model']); m.load_state_dict(torch.load(DJ + '/stemlab/weights/bsr4/model_bs_roformer_ep_17_sdr_9.6568.ckpt', map_location='cpu', weights_only=True, mmap=True), assign=True)
y = run(m); print('ep_17', 'drums', snr(y[names.index('drums')].T, T['drums']), 'vocals', snr(y[names.index('vocals')].T, T['vocals']), 'params M', round(sum(p.numel() for p in m.parameters()) / 1e6, 1), flush=True)
print('mix itself', 'drums', snr(x, T['drums']), 'vocals', snr(x, T['vocals']), 'mix/4', snr(x / 4, T['drums']), snr(x / 4, T['vocals']))
