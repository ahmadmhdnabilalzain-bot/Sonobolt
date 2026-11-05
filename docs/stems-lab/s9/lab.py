"""Post-processing lab over cached model outputs: recipes -> judge + known-stem numbers. Usage: lab.py RECIPE... [--items r06,c19,b0]"""
import argparse, json, os, sys, time, warnings
import numpy as np, soundfile as sf
from scipy.signal import stft, istft, butter, sosfiltfilt, find_peaks
from scipy.ndimage import uniform_filter, median_filter, uniform_filter1d
warnings.filterwarnings('ignore')
from djai.lean.ears import stemcheck as C
DJ = os.environ['DJ'].replace('/c/', 'C:/'); W = DJ + '/work'; O = DJ + '/stemlab/out'; B = O + '/build'; S9 = DJ + '/stemlab/s9'; SR = 44100
WIN = {'06': 170., '19': 175., '22': 190.}
P9 = 'vocal bass guitar piano keys synth strings accordion organ'.split()


def rd(p): return sf.read(p, dtype='float64', always_2d=True)[0]


def load_item(kind, k):
    if kind == 'r':
        mix = rd(f'{O}/w{k}.wav'); n = len(mix); e = {}
        for h in 'drums bass other vocals'.split(): e['b' + h[0]] = rd(f'{B}/bsr4_{k}/{h}.wav')[:n]
        for h in P9 + ['drums']: e['m_' + h] = rd(f'{B}/a53_{k}/{h}.wav')[:n]
        return dict(name='r' + k, mix=mix, e=e, words=C.load_words(f'{W}/tracks/{k}/asr_mvsep.json', WIN[k], 60.), truth=None)
    if kind == 'c':
        d = f'{B}/ch_{k}'; mix = rd(f'{d}/mix.wav'); n = len(mix); e = {}
        for h in 'drums vocals'.split(): e['b' + h[0]] = rd(f'{B}/chb_{k}/{h}.wav')[:n]
        for h in P9: e['m_' + h] = rd(f'{B}/chm_{k}/{h}.wav')[:n]
        return dict(name='c' + k, mix=mix, e=e, words=None, truth={h: rd(f'{d}/{h}.wav') for h in ('drums', 'vocals', 'melody')})
    d = f'{W}/out/stc_bench/song{k}'; mix = rd(f'{d}/mix.wav'); n = len(mix); e = {}
    for h in 'drums bass other vocals'.split(): e['b' + h[0]] = rd(f'{S9}/bench/b0_{k}/{h}.wav')[:n]
    for h in P9: e['m_' + h] = rd(f'{S9}/bench/m0_{k}/{h}.wav')[:n]
    return dict(name='b' + k, mix=mix, e=e, words=C.load_words(f'{d}/asr.json'), truth={h: rd(f'{d}/{h}.wav') for h in ('drums', 'vocals', 'melody')})


# ------------------------------------------------------------------ DSP
def S(x, nf=4096, hop=1024):
    return np.stack([stft(x[:, c], nperseg=nf, noverlap=nf - hop, boundary='zeros')[2] for c in range(2)])


def iS(Z, n, nf=4096, hop=1024):
    y = np.stack([istft(Z[c], nperseg=nf, noverlap=nf - hop, boundary=True)[1] for c in range(2)], 1)
    if len(y) < n: y = np.pad(y, ((0, n - len(y)), (0, 0)))
    return y[:n]


def pw(Z, sm=1):
    P = (np.abs(Z) ** 2).sum(0)
    return np.maximum(uniform_filter(P, size=sm, mode='nearest'), 0.) if sm > 1 else P


def sharp(mix, ests, p=2., lam=1., nf=4096, hop=1024, sm=1):
    """Mask each estimate by |E|^p / sum |E|^p on the mix, blended with the estimate."""
    n = len(mix); Zx = S(mix, nf, hop); Zs = [S(e, nf, hop) for e in ests]
    Ps = [pw(z, sm) ** (p / 2) for z in Zs]; T = sum(Ps) + 1e-20
    return [iS((1 - lam) * z + lam * (P / T)[None] * Zx, n, nf, hop) for z, P in zip(Zs, Ps)]


def expander(target, others, r0=1., k=1., nf=4096, hop=1024, sm=3, lo=0.):
    """Attenuate target only where it is below r0 x the others, by (r/r0)^k. What is removed returns through mix - d - v."""
    n = len(target); Zt = S(target, nf, hop); Pt = pw(Zt, sm); Po = sum(pw(S(o, nf, hop), sm) for o in others) + 1e-20
    G = np.minimum(1., np.sqrt(Pt / Po) / r0) ** k
    if lo: G[np.fft.rfftfreq(nf, 1 / SR) < lo] = 1
    return iS(G[None] * Zt, n, nf, hop)


def claim(target, rest, r0=2., nf=4096, hop=1024, sm=3):
    """The part of ``rest`` in cells that ``target`` dominates by r0 or more (ramp to 1 at 2 r0)."""
    n = len(target); Pt = pw(S(target, nf, hop), sm); Zr = S(rest, nf, hop); Pr = pw(Zr, sm) + 1e-20
    H = np.clip(np.sqrt(Pt / Pr) / r0 - 1., 0, 1)
    return iS(H[None] * Zr, n, nf, hop)


def tonal_cut(d, m, nf=4096, hop=1024, beta=1., lo=200., hi=5000., tlen=19, flen=9, need_mel=True, depth=1.):
    """Reduce long stable partials in d; with need_mel only where the melody estimate holds energy too."""
    n = len(d); Z = S(d, nf, hop); A = np.sqrt(pw(Z))
    H = median_filter(A, size=(1, tlen), mode='nearest'); P = median_filter(A, size=(flen, 1), mode='nearest')
    T = H ** 2 / (H ** 2 + (beta * P) ** 2 + 1e-20)
    if need_mel:
        T = T * np.clip(np.sqrt(pw(S(m, nf, hop))) / (A + 1e-12), 0, 1)
    fr = np.fft.rfftfreq(nf, 1 / SR); T[(fr < lo) | (fr > hi)] = 0
    return iS((1 - depth * T)[None] * Z, n, nf, hop)


def hits(mono, rel=.05, gap=.06):
    h, w = SR // 1000, SR // 200; c = np.concatenate(([0.], np.cumsum(mono ** 2))); i = np.arange(0, len(mono) - w, h)
    e = (c[i + w] - c[i]) / w; rise = np.maximum(e[5:] - e[:-5], 0); ref = np.percentile(rise, 99.8)
    return i[find_peaks(rise, height=rel * ref, distance=int(gap * 1000))[0]] + w if ref > 1e-10 else np.zeros(0, int)


def deecho(d, hz=3000., pre_ms=30., margin_ms=2., order=2, atten_db=12.):
    """Above hz: duck the run-up to each HF attack back to the level just before it."""
    sos = butter(order, hz, 'hp', fs=SR, output='sos'); hf = sosfiltfilt(sos, d, axis=0); lf = d - hf
    g = np.ones(len(d)); env = np.sqrt(uniform_filter1d((hf ** 2).mean(1), int(.003 * SR)))
    a, m = int(pre_ms * SR / 1000), int(margin_ms * SR / 1000); fl = 10 ** (-atten_db / 20)
    for h in hits(hf.mean(1)):
        if h - 2 * a < 0: continue
        base = env[h - 2 * a:h - a].mean() + 1e-12; run = env[h - a:h - m] + 1e-12
        g[h - a:h - m] = np.minimum(g[h - a:h - m], np.clip(base / run, fl, 1.))
    return lf + hf * uniform_filter1d(g, 90, mode='nearest')[:, None]


def mwf(mix, ests, iters=1, nf=4096, hop=1024, block=0, p=1.):
    """Multichannel Wiener filter (Nugraha/norbert form): per-source PSD v and per-frequency 2x2 spatial covariance R from the estimates,
    y_j = v_j R_j (sum v_k R_k)^-1 x, optional EM refinement. p>1 sharpens the PSDs. block = frames per covariance block (0: whole file)."""
    n = len(mix); X = np.moveaxis(S(mix, nf, hop), 0, -1).astype(np.complex64); Y = [np.moveaxis(S(e, nf, hop), 0, -1).astype(np.complex64) for e in ests]
    for _ in range(iters):
        V, R = [], []
        for y in Y:
            v = (np.abs(y) ** 2).mean(-1); w = v + 1e-10
            if block:
                T = y.shape[1]; Rj = np.zeros(y.shape[:2] + (2, 2), np.complex64)
                for a in range(0, T, block):
                    yb = y[:, a:a + block]; num = np.einsum('ftc,ftd->fcd', yb, yb.conj()); den = v[:, a:a + block].sum(1) + 1e-10
                    Rj[:, a:a + block] = (num / den[:, None, None])[:, None]
            else:
                num = np.einsum('ftc,ftd->fcd', y, y.conj()); den = v.sum(1) + 1e-10; Rj = (num / den[:, None, None])[:, None]
            V.append(v ** p); R.append(Rj)
        Cx = sum(v[..., None, None] * r for v, r in zip(V, R)); Cx = Cx + 1e-10 * np.eye(2, dtype=np.complex64)
        det = Cx[..., 0, 0] * Cx[..., 1, 1] - Cx[..., 0, 1] * Cx[..., 1, 0]; det = np.where(np.abs(det) < 1e-16, 1e-16, det)
        Ci = np.stack([np.stack([Cx[..., 1, 1], -Cx[..., 0, 1]], -1), np.stack([-Cx[..., 1, 0], Cx[..., 0, 0]], -1)], -2) / det[..., None, None]
        CiX = np.einsum('ftcd,ftd->ftc', Ci, X); Y = [v[..., None] * np.einsum('ftcd,ftd->ftc', r if r.shape[1] > 1 else np.broadcast_to(r, X.shape[:2] + (2, 2)), CiX) for v, r in zip(V, R)]
    return [iS(np.moveaxis(y, -1, 0), n, nf, hop) for y in Y]


# ------------------------------------------------------------------ recipes
def parse(name, X, it):
    """Steps joined by '+', each 'op:a=b,c=d', starting from BS-Roformer drums and Mega53 vocals."""
    e = it['e']; d, v = e['bd'], e['m_vocal']
    for st in name.split('+'):
        op, _, a = st.partition(':'); kw = {x.split('=')[0]: float(x.split('=')[1]) for x in a.split(',') if x}
        nf = int(kw.pop('nf', 4096)); hop = nf // 4; sm = int(kw.pop('sm', 3))
        if op == 'base': pass
        elif op == 'tta':
            k = it['name'][1:] if it['name'][0] == 'r' else it['name']; n = len(X)
            d = (d + rd(f'{S9}/tta/b1_{k}/drums.wav')[:n]) / 2; bv = (e['bv'] + rd(f'{S9}/tta/b1_{k}/vocals.wav')[:n]) / 2; mv = (e['m_vocal'] + rd(f'{S9}/tta/m1_{k}/vocal.wav')[:n]) / 2
            e = {**e, 'bd': d, 'bv': bv, 'm_vocal': mv}; v = mv
        elif op == 'cd': d = kw.get('w', 1.) * rd(f"{S9}/casc/{it['name']}/d_b/drums.wav")[:len(X)] + (1 - kw.get('w', 1.)) * d
        elif op == 'cv': v = kw.get('w', 1.) * rd(f"{S9}/casc/{it['name']}/v_m/vocal.wav")[:len(X)] + (1 - kw.get('w', 1.)) * v
        elif op == 'cm': v = v + kw.get('w', 1.) * rd(f"{S9}/casc/{it['name']}/m_m/vocal.wav")[:len(X)]
        elif op == 'vblend': v = (1 - kw['w']) * e['m_vocal'] + kw['w'] * e['bv'][:len(X)]
        elif op == 'dblend': d = (1 - kw['w']) * e['bd'] + kw['w'] * e['m_drums']
        elif op == 'sharp':
            d, v, _ = sharp(X, [d, v, X - d - v], p=kw.get('p', 2.), lam=kw.get('lam', 1.), nf=nf, hop=hop, sm=sm if 'sm' in a else 1)
        elif op == 'mwf':
            d, v, _ = mwf(X, [d, v, X - d - v], iters=int(kw.get('it', 1)), nf=nf, hop=hop, block=int(kw.get('block', 0)), p=kw.get('p', 1.))
        elif op == 'dexp': d = expander(d, [X - d - v, v], r0=kw.get('r0', 1.), k=kw.get('k', 1.), nf=nf, hop=hop, sm=sm, lo=kw.get('lo', 0.))
        elif op == 'vexp': v = expander(v, [X - d - v, d], r0=kw.get('r0', 1.), k=kw.get('k', 1.), nf=nf, hop=hop, sm=sm)
        elif op == 'vclaim': v = v + claim(v, X - d - v, r0=kw.get('r0', 2.), nf=nf, hop=hop, sm=sm)
        elif op == 'dclaim': d = d + claim(d, X - d - v, r0=kw.get('r0', 2.), nf=nf, hop=hop, sm=sm)
        elif op == 'tonal':
            d = tonal_cut(d, X - d - v, nf=nf, hop=hop, beta=kw.get('beta', 1.), lo=kw.get('lo', 200.), hi=kw.get('hi', 5000.), tlen=int(kw.get('t', 19)), flen=int(kw.get('f', 9)), need_mel=bool(kw.get('mel', 1)), depth=kw.get('depth', 1.))
        elif op == 'deecho': d = deecho(d, hz=kw.get('hz', 3000.), pre_ms=kw.get('pre', 30.), atten_db=kw.get('db', 12.))
        else: raise ValueError(op)
    return d, v


# ------------------------------------------------------------------ scoring
def db(a, b): return float(10 * np.log10(a / (b + 1e-20) + 1e-12))


def sdr(e, r): return db(np.sum(r ** 2), np.sum((e - r) ** 2))


def known(d, v, m, T):
    """SDR vs truth; drum error located by which true source dominates each cell, re true drums (as chimera_score)."""
    D, V, M = T['drums'], T['vocals'], T['melody']; n = min(len(d), len(D)); D, V, M = D[:n], V[:n], M[:n]; d, v, m = d[:n], v[:n], m[:n]
    PD, PV, PM = (np.abs(S(x, 2048, 512)) ** 2 for x in (D, V, M)); t = PD + PV + PM + 1e-20
    E = np.abs(S(d - D, 2048, 512)) ** 2; Em = np.abs(S(m - M, 2048, 512)) ** 2
    return dict(sD=sdr(d, D), sV=sdr(v, V), sM=sdr(m, M), vcell=db((PV / t * E).sum(), PD.sum()), mcell=db((PM / t * E).sum(), PD.sum()), vinm=db((PV / t * Em).sum(), PM.sum()))


ORDER = ('vocals_in_drums', 'melody_in_drums', 'vocals_in_melody', 'drums_in_melody', 'drums_in_vocals', 'melody_in_vocals')


def evaluate(name, items):
    rows = []; t0 = time.time()
    for it in items:
        X = it['mix']; d, v = parse(name, X, it); m = X - d - v
        r = C.check(X, d, v, m, SR, it['words']); n = r['numbers']
        row = dict(item=it['name'], score=r['score'], verdict=r['verdict'], leak=[n['leak'][k]['re_stem_db'] for k in ORDER], sust=n['drums_tonal']['sustained_db'], pre=n['pre_echo']['rise_db'],
                   noise=n['musical_noise']['vocals']['spottiness_db'], floor=n['vocal_floor']['floor_db'], gate=[n['gating']['vocals']['steps_per_min'], n['gating']['melody']['steps_per_min']],
                   chop=n['chopped']['share'], find=[(f['code'], f['effective_severity']) for f in r['findings']])
        if it['truth']: row.update(known(d, v, m, it['truth']))
        rows.append(row)
    return rows, time.time() - t0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('recipes', nargs='+'); ap.add_argument('--items', default='r06,r19,r22'); ap.add_argument('--log', default=S9 + '/lab.jsonl'); ap.add_argument('--brief', action='store_true')
    a = ap.parse_args(); items = [load_item(x[0], x[1:]) for x in a.items.split(',')]
    for name in a.recipes:
        rows, t = evaluate(name, items)
        with open(a.log, 'a') as f: f.write(json.dumps(dict(recipe=name, rows=rows)) + '\n')
        real = [r for r in rows if r['item'][0] == 'r']; kn = [r for r in rows if 'sD' in r]
        L = lambda k, i: np.mean([r['leak'][i] for r in real]) if real else 0
        print(f"{name:44s} real {np.mean([r['score'] for r in real]) if real else 0:.2f} [" + ' '.join(f"{r['score']:.1f}" for r in real) + ']' + (' | mean v>d %.1f m>d %.1f v>m %.1f d>m %.1f d>v %.1f m>v %.1f sust %.1f pre %.1f' % (L(0, 0), L(0, 1), L(0, 2), L(0, 3), L(0, 4), L(0, 5), np.mean([max(r['sust'], -60) for r in real]), np.mean([r['pre'] for r in real])) if real else '') + (' | sD %.2f sV %.2f sM %.2f vc %.1f mc %.1f vm %.1f [%s]' % (*(np.mean([r[k] for r in kn]) for k in ('sD', 'sV', 'sM', 'vcell', 'mcell', 'vinm')), ' '.join(f"{r['sD']:.1f}" for r in kn)) if kn else '') + f' {t:.0f}s', flush=True)
        if not a.brief:
            for r in rows: print('     ', r['item'], r['score'], ' '.join(f'{c}:{e:.2f}' for c, e in r['find']), 'gate', r['gate'], 'chop', r['chop'], 'noise', r['noise'], flush=True)
