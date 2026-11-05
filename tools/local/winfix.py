import sys
p=sys.argv[1]; s=open(p,encoding='utf-8',newline='').read()
old='''            f = deck_dir / f"{i + 1:02d}_{d.name}_{attr}.npy"
            f.unlink(missing_ok=True)        # may be a link into the revise cache: never write through it
'''
new='''            f = deck_dir / f"{i + 1:02d}_{d.name}_{attr}.npy"
            setattr(d, attr, None)           # Windows cannot delete a file that is still memory-mapped
            gc.collect()
            f.unlink(missing_ok=True)        # may be a link into the revise cache: never write through it
'''
assert old in s and '\nimport gc\n' not in s
s=s.replace(old,new)
i=s.index('\nimport ')
s=s[:i]+'\nimport gc'+s[i:]
open(p,'w',encoding='utf-8',newline='').write(s)
