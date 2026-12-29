# WIP, unfinished (29 Dec 2026): paths point into the old session's scratch and must be changed. See ../20261229-lyrics.md.
# Word error per listener against the published text as the reader timed it (Arabic, own songs) or the annotation
# (JamendoLyrics), and how often a word two listeners both give is right. Numbers only.
import sys, json, pickle, re, unicodedata, csv, collections
from pathlib import Path
sys.path[:0]=["/home/user/Sonobolt/src","/home/user/Sonobolt/tools/lyrics"]
S=Path("/tmp/claude-0/s/915054822403/scratchpad"); O=S/"asr"
import align_bench as A
def fold(w):
    w=unicodedata.normalize("NFKC",w).lower()
    w="".join(c for c in unicodedata.normalize("NFD",w) if unicodedata.category(c)!="Mn" and c!="\u0640")
    w=re.sub("[أإآٱ]","ا",w).replace("ى","ي").replace("ة","ه").replace("ؤ","و").replace("ئ","ي")
    return "".join(c for c in w if c.isalnum())
def words(rows): return [(fold(t),a,b) for t,a,b in rows if fold(t)]
def match(ref,hyp):
    """Levenshtein on words: (errors, {reference index: hypothesis index} of equal pairs)."""
    n,m=len(ref),len(hyp)
    D=[[0]*(m+1) for _ in range(n+1)]
    for i in range(n+1): D[i][0]=i
    for j in range(m+1): D[0][j]=j
    for i in range(1,n+1):
        for j in range(1,m+1):
            D[i][j]=min(D[i-1][j-1]+(ref[i-1][0]!=hyp[j-1][0]),D[i-1][j]+1,D[i][j-1]+1)
    i,j,eq=n,m,{}
    while i and j:
        if D[i][j]==D[i-1][j-1]+(ref[i-1][0]!=hyp[j-1][0]):
            if ref[i-1][0]==hyp[j-1][0]: eq[i-1]=j-1
            i,j=i-1,j-1
        elif D[i][j]==D[i-1][j]+1: i-=1
        else: j-=1
    return D[n][m],eq
def truth(name):
    if name.startswith("j"):
        import hear
        stem=hear.jam()[int(name[1:])][0]
        ws=[w for w in (S/"jamendo/lyrics"/f"{stem}.words.txt").read_text(encoding="utf-8").splitlines() if w.strip()]
        rows=list(csv.DictReader(open(S/"jamendo/annotations/words"/f"{stem}.csv",encoding="utf-8")))
        return words([(w,float(r["word_start"]),float(r["word_end"])) for w,r in zip(ws,rows)])
    rec=pickle.load(open(S/"work/rec_now.pkl","rb"))[name]
    lines=sorted((l for s in rec["sections"] for l in s["lines"] if l["from"]=="reference"),key=lambda l:l["start_s"])
    return words([(w["w"],w["start_s"],w["end_s"]) for l in lines for w in l["words"]])
def near(a,b,tol=1.5): return abs((a[1]+a[2])/2-(b[1]+b[2])/2)<=tol
def report(songs,models):
    tot=collections.Counter()
    for no in songs:
        ref=truth(no); hyps={m:words(json.loads((O/f"{m}.{no}.json").read_text())) for m in models if (O/f"{m}.{no}.json").is_file()}
        tot["ref"]+=len(ref)
        right={}
        for m,h in hyps.items():
            err,eq=match(ref,h); right[m]={j for i,j in eq.items() if near(ref[i],h[j],3.0)}
            tot[m,"err"]+=err; tot[m,"hit"]+=len(right[m]); tot[m,"said"]+=len(h); tot[m,"ref"]+=len(ref); tot[m,"songs"]+=1
        heard={m:{i for i,j in match(ref,h)[1].items() if near(ref[i],h[j],3.0)} for m,h in hyps.items()}
        for a in hyps:
            for b in hyps:
                if a<b:
                    used=set()
                    for i,x in enumerate(hyps[a]):
                        j=next((j for j,y in enumerate(hyps[b]) if j not in used and y[0]==x[0] and near(x,y,1.0)),None)
                        if j is not None:
                            used.add(j); tot[a,b,"agree"]+=1; tot[a,b,"right"]+=i in right[a]
                    tot[a,b,"either"]+=len(heard[a]|heard[b]); tot[a,b,"ref"]+=len(ref)
    for m in models:
        if tot[m,"ref"]:
            print(f"  {m:8s} songs {tot[m,'songs']}: word error {tot[m,'err']/tot[m,'ref']*100:5.1f} % | share of the text's words it heard {tot[m,'hit']/tot[m,'ref']*100:4.1f} % | of its own words, right {tot[m,'hit']/max(tot[m,'said'],1)*100:4.1f} %")
    for a in models:
        for b in models:
            if a<b and tot[a,b,"ref"]:
                print(f"  {a}+{b}: both give {tot[a,b,'agree']} words, right {tot[a,b,'right']/max(tot[a,b,'agree'],1)*100:.1f} % (= {tot[a,b,'right']/tot[a,b,'ref']*100:.1f} % of the text confirmed by both) | heard by at least one {tot[a,b,'either']/tot[a,b,'ref']*100:.1f} %")
if __name__=="__main__":
    for title,songs in (a.split("=") for a in sys.argv[1:]):
        print(title); report(songs.split(","),("large","nano","whisper"))
