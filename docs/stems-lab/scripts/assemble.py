"""Mega53 heads -> vocals, drums, bass, guitar, piano, other. Drums = mix minus non-drum heads, added loudest first while each lowers the residual.
usage: -I assemble.py HEADS_DIR MIX.wav OUT [--blend DRUMS.wav] | assemble.py --selftest
The selection uses the mix only, never a reference. The six outputs sum to the mix."""
import json, os, sys
import numpy as np, soundfile as sf

ALWAYS = ('vocal', 'bass', 'guitar', 'piano')  # stems the product needs; the rest only exist to clean the drum residual

def greedy_residual(mix, heads):
    """mix - selected heads, loudest head first; a head is kept only if it lowers residual energy (overlapping heads would over-subtract)."""
    r = mix.copy(); kept = []
    for k in sorted(heads, key=lambda k: -np.mean(heads[k] ** 2)):
        t = r - heads[k]
        if np.mean(t ** 2) < np.mean(r ** 2): r, kept = t, kept + [k]
    return r, kept

def split(mix, heads, blend=None):
    d, kept = greedy_residual(mix, heads)
    if blend is not None: d = (d + blend) / 2
    out = dict(vocals=heads['vocal'], drums=d, bass=heads['bass'], guitar=heads['guitar'], piano=heads['piano'])
    out['other'] = mix - sum(out.values())  # ponytail: leftovers (and any head overlap) land in other, so the sum is exact
    return out, kept

def selftest():
    rng = np.random.default_rng(0); n = 44100
    v, b, g, p, dr = (rng.normal(0, s, (n, 2)) for s in (.2, .1, .05, .02, .15))
    mix = v + b + g + p + dr
    heads = dict(vocal=v, bass=b, guitar=g, piano=p, keys=g * .9)  # keys overlaps guitar: must not be subtracted twice
    out, kept = split(mix, heads)
    assert np.allclose(sum(out.values()), mix), 'stems must sum to the mix'
    assert kept[:2] == ['vocal', 'bass'] and not ('keys' in kept and 'guitar' in kept), kept
    assert 10 * np.log10(np.sum(dr ** 2) / np.sum((out['drums'] - dr) ** 2)) > 15
    print('selftest ok', kept)

if __name__ == '__main__':
    if sys.argv[1] == '--selftest': selftest(); sys.exit()
    d, m, o = sys.argv[1:4]
    mix, sr = sf.read(m, dtype='float32', always_2d=True); assert sr == 44100
    heads = {f[:-4]: sf.read(os.path.join(d, f), dtype='float32', always_2d=True)[0] for f in os.listdir(d) if f.endswith('.wav')}
    want = 'vocal bass guitar piano keys synth strings accordion organ'.split()
    heads = {k: heads[k] for k in want}
    n = min(len(mix), *[len(v) for v in heads.values()]); mix = mix[:n]; heads = {k: v[:n] for k, v in heads.items()}
    blend = sf.read(sys.argv[sys.argv.index('--blend') + 1], dtype='float32', always_2d=True)[0][:n] if '--blend' in sys.argv else None
    out, kept = split(mix, heads, blend)
    os.makedirs(o, exist_ok=True)
    for k, v in out.items(): sf.write(os.path.join(o, k + '.wav'), v, sr, subtype='FLOAT')
    json.dump(dict(kept=kept, blend=bool(blend is not None)), open(os.path.join(o, 'kept.json'), 'w')); print(o, kept)
