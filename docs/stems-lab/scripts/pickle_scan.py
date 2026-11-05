"""List every GLOBAL a checkpoint's pickle would import, without loading it."""
import pickletools, sys, zipfile
for p in sys.argv[1:]:
    z = zipfile.ZipFile(p)
    pk = [n for n in z.namelist() if n.endswith('.pkl')]
    g = set(); s = []
    for op, arg, _ in pickletools.genops(z.read(pk[0])):
        if op.name == 'GLOBAL': g.add(arg)
        elif op.name in ('SHORT_BINUNICODE', 'BINUNICODE'): s.append(arg)
        elif op.name == 'STACK_GLOBAL': g.add(' '.join(s[-2:]))
    print(p, len(z.namelist()), 'entries; globals:', sorted(g))
