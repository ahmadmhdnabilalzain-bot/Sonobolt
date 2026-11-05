"""Score stem recipes from cached model outputs with the unchanged judge. No inference and no MVSEP or SW material here.
usage: evalw.py RECIPE... [--items 30,26,25] [--bench 0,1] [--log res.jsonl]
RECIPE: drums/vocals[/clean], e.g. ep17/base  huge/kj/none  ep17+huge/mega.5+kj.5  imin:ep17,huge/base
drums atoms ep17 scnetxl huge bsconf; vocals atoms mega ep17 kj scnetxl huge bsconf; 'base' vocals = mega.75+ep17.25;
'a+b' equal mean, 'a.3+b.7' weighted, 'imin:a,b' per-cell smaller magnitude. clean: tonal+deecho (default) or none."""
import argparse, json, os, sys, time, warnings
DJ = 'C:/Users/Opera/Projects/DJAI-lean'
sys.path.insert(0, DJ + '/stemsl/src')
import numpy as np, soundfile as sf
warnings.filterwarnings('ignore')
from djai.lean import stems_local as L
from djai.lean.ears import stemcheck as C
F = DJ + '/stemlab/s9/final'; S9 = DJ + '/stemlab/s9'; O = DJ + '/stemlab/s10/out'; B = DJ + '/stemlab/s10/bench'; SR = 44100
WIN = json.load(open(F + '/windows.json'))
def rd(p, n=None):
    x = sf.read(p, dtype='float32', always_2d=True)[0]; return x if n is None else x[:n]
_cache = {}
def atom(name, stem, it):
    k = (name, stem, it['k'])
    if k not in _cache:
        n = len(it['mix']); nn = it['k']
        if it['bench']:
            b0, m0 = f"{S9}/bench/b0_{nn}", f"{S9}/bench/m0_{nn}"
        else:
            b0, m0 = f'{F}/b0_{nn}', f'{F}/m0_{nn}'
        p = {'ep17': f'{b0}/{stem}.wav', 'mega': f'{m0}/vocal.wav' if stem == 'vocals' else f'{m0}/{stem}.wav'}.get(name) or f"{O}/{ {'huge': 'hugescnet'}.get(name, name)}/{'b' + nn if it['bench'] else nn}/{stem}.wav"
        _cache[k] = rd(p, n)
    return _cache[k]
def S(x): return L._stft(x)
def make(expr, stem, it):
    if expr == 'base': expr = 'mega.75+ep17.25'
    if expr.startswith('imin:'):
        a, b = [atom(x, stem, it) for x in expr[5:].split(',')]
        Za, Zb = S(a), S(b); pick = (np.abs(Za) ** 2).sum(0) <= (np.abs(Zb) ** 2).sum(0)
        return L._istft(np.where(pick[None], Za, Zb), len(a))
    parts = expr.split('+'); y = 0; ws = []
    for p in parts:
        nm, _, w = p.partition('.'); ws.append((nm, float('0.' + w) if w else 1.0 / len(parts)))
    return sum(w * atom(nm, stem, it) for nm, w in ws)
def known(d, v, m, T):
    db = lambda a, b: float(10 * np.log10(a / (b + 1e-20)))
    return {f's{k}': round(db((T[n] ** 2).sum(), ((e - T[n]) ** 2).sum()), 2) for k, n, e in (('D', 'drums', d), ('V', 'vocals', v), ('M', 'melody', m))}
ORDER = ('vocals_in_drums', 'melody_in_drums', 'vocals_in_melody', 'drums_in_melody', 'drums_in_vocals', 'melody_in_vocals')
def evaluate(rcp, it):
    p = rcp.split('/'); dx, vx = p[0], p[1]; clean = (p[2] if len(p) > 2 else 'clean') != 'none'
    X = it['mix']; d = make(dx, 'drums', it); v = make(vx, 'vocals', it)
    if clean:
        d = L.deecho(L.tonal_cut(d, X - d - v, SR, **L.SETTINGS['tonal']), SR, **L.SETTINGS['deecho'])
    m = X - d - v
    r = C.check(X, d, v, m, SR, it['words']); nu = r['numbers']
    row = dict(recipe=rcp, item=it['k'], score=r['score'], verdict=r['verdict'], leak={k[:1] + '>' + k.split('_')[-1][:1]: nu['leak'][k]['re_stem_db'] for k in ORDER}, pre=nu['pre_echo']['rise_db'], sust=nu['drums_tonal']['sustained_db'], find=[(f['code'], round(f['effective_severity'], 2)) for f in r['findings']])
    if it['bench']: row.update(known(d, v, m, it['truth']))
    else:
        r0 = C.check(X, d, v, m, SR, None); row['score_nowords'] = r0['score']
    return row
ap = argparse.ArgumentParser(); ap.add_argument('recipes', nargs='+'); ap.add_argument('--items', default='30,26,25'); ap.add_argument('--bench', default='0,1'); ap.add_argument('--log', default=DJ + '/stemlab/s10/res.jsonl'); a = ap.parse_args()
items = []
for nn in filter(None, a.items.split(',')):
    w = WIN[nn]; items.append(dict(k=nn, bench=False, genre=w['genre'], mix=rd(f'{F}/w{nn}.wav'), words=C.load_words(w['asr'], w['start'], 60.)))
for nn in filter(None, a.bench.split(',')):
    d = f'{B}/song{nn}'; items.append(dict(k=nn, bench=True, genre='bench', mix=rd(d + '/mix.wav'), words=C.load_words(d + '/asr.json'), truth={h: rd(f'{d}/{h}.wav') for h in ('drums', 'vocals', 'melody')}))
for rcp in a.recipes:
    rows = []
    for it in items:
        try: rows.append(evaluate(rcp, it))
        except FileNotFoundError as e: print('missing', rcp, it['k'], e)
    with open(a.log, 'a') as f:
        for r in rows: f.write(json.dumps(r) + '\n')
    real = [r for r in rows if 'score_nowords' in r]; kn = [r for r in rows if 'sD' in r]
    print(f'{rcp:34s} ' + ' '.join(f"{r['item']}:{r['score']:.1f}" for r in real) + (f" mean {np.mean([r['score'] for r in real]):.2f} nw {np.mean([r['score_nowords'] for r in real]):.2f}" if real else '') + (' | bench sD %.1f sV %.1f sM %.1f' % tuple(np.mean([r[k] for r in kn]) for k in ('sD', 'sV', 'sM')) if kn else ''), flush=True)
    for r in real: print('   ', r['item'], ' '.join(f"{k} {v:.0f}" for k, v in r['leak'].items()), 'pre', r['pre'], ' '.join(f'{c}:{s}' for c, s in r['find']), flush=True)
