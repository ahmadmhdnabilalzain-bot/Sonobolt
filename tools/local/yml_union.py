import re
p='.github/workflows/lean-tests.yml'
s=open(p,encoding='utf-8',newline='').read()
while True:
    m=re.search(r'<<<<<<<[^\n]*\n(.*?)=======\n(.*?)>>>>>>>[^\n]*\n',s,re.S)
    if not m: break
    a,b=m.group(1),m.group(2); ta=a.split(); tb=b.split()
    extra=[t for t in tb if t.startswith('tests/') and t not in ta]
    i=max(k for k,t in enumerate(ta) if t.startswith('tests/'))
    s=s[:m.start()]+re.match(r'\s*',a).group(0)+' '.join(ta[:i+1]+extra+ta[i+1:])+'\n'+s[m.end():]
open(p,'w',encoding='utf-8',newline='').write(s)
