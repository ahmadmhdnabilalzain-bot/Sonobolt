"""Owner's final test: 60 s windows of 8 genres through the judge, using stems_local's own clean-up functions.
usage: final_eval.py [--tta] ; writes final/table.json and prints the table. PYTHONPATH: stemsl/src (module), then judge from the same tree."""
import argparse, json, os, sys, warnings
import numpy as np, soundfile as sf
warnings.filterwarnings('ignore')
from djai.lean import stems_local as L
from djai.lean.ears import stemcheck as C
from drumlab_dec import dec
DJ = os.environ['DJ'].replace('/c/', 'C:/'); W = DJ + '/work'; F = DJ + '/stemlab/s9/final'; SR = 44100
ap = argparse.ArgumentParser(); ap.add_argument('--tta', action='store_true'); ap.add_argument('--only', default=''); a = ap.parse_args()
def rd(p): return sf.read(p, dtype='float32', always_2d=True)[0]
def est(nn, r, h, n):
    y = rd(f'{F}/{r}0_{nn}/{h}.wav')[:n]
    p = f'{F}/{r}1_{nn}/{h}.wav'
    return (y + rd(p)[:n]) / 2 if a.tta and os.path.exists(p) else y
win = json.load(open(f'{F}/windows.json')); out = {}
ROW = '{:22s} {:>3s} {:>11s} {:>11s} {:>11s} | {:>6s} {:>6s} {:>6s} {:>6s} {:>6s} {:>6s} {:>6s} {:>5s}  {}'
print(ROW.format('genre', 'song', 'local', 'raw models', 'MVSEP', 'v>d', 'm>d', 'v>m', 'd>m', 'd>v', 'm>v', 'sust', 'pre', 'findings'))
for nn, w in win.items():
    if a.only and nn not in a.only.split(','): continue
    if not os.path.exists(f'{F}/m0_{nn}/vocal.wav'): continue
    X = rd(f'{F}/w{nn}.wav'); n = len(X); words = C.load_words(w['asr'], w['start'], 60.)
    d0 = est(nn, 'b', 'drums', n); v = 0.75 * est(nn, 'm', 'vocal', n) + 0.25 * est(nn, 'b', 'vocals', n)
    raw = C.check(X, d0, est(nn, 'm', 'vocal', n), X - d0 - est(nn, 'm', 'vocal', n), SR, words)
    d = L.deecho(L.tonal_cut(d0, X - d0 - v, SR, **L.SETTINGS['tonal']), SR, **L.SETTINGS['deecho']); m = X - d - v
    r = C.check(X, d, v, m, SR, words); nu = r['numbers']; lk = nu['leak']
    o = f'{F}/stems_{nn}'; os.makedirs(o, exist_ok=True)
    for k, y in (('drums', d), ('vocals', v), ('melody', m)): sf.write(f'{o}/{k}.wav', y, SR, subtype='FLOAT')
    mv = None; mp = f'{W}/mvsep/{nn}/drums.mp3'
    if os.path.exists(mp):
        s = w['start'] * SR; Dm, Vm = dec(mp)[s:s + n].astype(np.float32), dec(f'{W}/mvsep/{nn}/vocals.mp3')[s:s + n].astype(np.float32)
        mv = C.check(X, Dm, Vm, X - Dm - Vm, SR, words)
    g = lambda k: f"{lk[k]['re_stem_db']:.0f}"
    fmt = lambda q: f"{q['verdict'][:4]} {q['score']:.1f}"
    print(ROW.format(w['genre'], nn, fmt(r), fmt(raw), fmt(mv) if mv else 'none', g('vocals_in_drums'), g('melody_in_drums'), g('vocals_in_melody'), g('drums_in_melody'), g('drums_in_vocals'), g('melody_in_vocals'), f"{nu['drums_tonal']['sustained_db']:.0f}", f"{nu['pre_echo']['rise_db'] or 0:.1f}", ' '.join(f"{f['code']}:{f['effective_severity']:.2f}" for f in r['findings'])), flush=True)
    print(f"    level drums {nu['level_re_mix_db']['drums']:.1f} vocals {nu['level_re_mix_db']['vocals']:.1f} melody {nu['level_re_mix_db']['melody']:.1f}; sum {nu['sum']['residual_db']}; lag {nu['alignment']['stem_lag']}; gating {nu['gating']['vocals']['steps_per_min']}/{nu['gating']['melody']['steps_per_min']}; chop {nu['chopped']['share']}; hits {nu['hits']}" + (f"; MVSEP findings " + ' '.join(f"{f['code']}:{f['effective_severity']:.2f}" for f in mv['findings']) if mv else ''), flush=True)
    out[nn] = dict(genre=w['genre'], local=r['score'], local_verdict=r['verdict'], raw=raw['score'], mvsep=mv['score'] if mv else None, mvsep_verdict=mv['verdict'] if mv else None, numbers=nu, findings=[(f['code'], f['effective_severity']) for f in r['findings']])
    json.dump(out, open(f'{F}/table{"_tta" if a.tta else ""}.json', 'w'), indent=1, default=str)
if out:
    s = [v['local'] for v in out.values()]; ms = [(v['local'], v['mvsep']) for v in out.values() if v['mvsep'] is not None]
    print(f"mean local {np.mean(s):.2f} min {min(s)}; raw {np.mean([v['raw'] for v in out.values()]):.2f}" + (f"; on MVSEP songs local {np.mean([x for x, _ in ms]):.2f} vs MVSEP {np.mean([y for _, y in ms]):.2f}" if ms else ''))
