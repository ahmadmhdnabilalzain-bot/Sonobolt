"""List every global a torch zip checkpoint's pickle would import, without unpickling it."""
import collections, pickletools, sys, zipfile
for ck in sys.argv[1:]:
    with zipfile.ZipFile(ck) as z:
        names = [n for n in z.namelist() if n.endswith('.pkl')]
        g = collections.Counter(); strs = []
        for n in names:
            prev = []
            for o, v, _ in pickletools.genops(z.read(n)):
                if o.name == 'GLOBAL': g[v] += 1
                elif o.name == 'STACK_GLOBAL': g[' '.join(prev[-2:])] += 1
                if isinstance(v, str) and o.name in ('SHORT_BINUNICODE', 'BINUNICODE'): prev.append(v); strs.append(v)
        print(ck.rsplit('/', 1)[-1], len(z.namelist()), 'entries', names, dict(g)); print('   first strings', [s for s in strs if not s.isdigit()][:12])
