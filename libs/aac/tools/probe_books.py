"""Finds the eleven code books for lines and writes book1.json to book11.json into the current folder. See probe.py."""
from probe import *
MAXLEN={1:11,2:9,3:16,4:12,5:13,6:11,7:12,8:10,9:15,10:12,11:12}
D={1:4,2:4,3:4,4:4}
SF=120
g=2**((SF-100)/4)
def run(cb,L):
    """|values| of the first tuple for every pattern of L bits."""
    dim=D.get(cb,2); out={}
    todo=list(range(1<<L))
    tails=["0"*z+"1"*500 for z in (range(8,90) if cb==11 else (0,))]
    bands=14 if dim==4 else 8
    for tail in tails:
        d=Dec(); d(SIL); d(SIL); left=[]
        prev=None; keep=[]
        def flush(): pass
        for v in todo:
            y=None
            a=d(frame(cb,SF,format(v,"0%db"%L),bands=bands,tail=tail))
            if a is None:
                left.append(v); d=Dec(); d(SIL); d(SIL); continue
            b=d(SIL)
            # two outputs hold the frame: overlap with silence on both sides
            X=mdct(np.concatenate([a,b])*32768.0,4)
            q=np.sign(X)*(np.abs(X)/g)**.75
            r=np.rint(q)
            if np.abs(q-r).max()>0.02: left.append(v); d=Dec(); d(SIL); d(SIL); continue
            out[v]=tuple(int(t) for t in r[:dim])
        todo=left
        pass
        if not todo: break
    return out,todo
res={}
for cb in ([int(a) for a in sys.argv[1:]] or MAXLEN):
    L=MAXLEN[cb]; o,left=run(cb,L)
    signed=cb in (1,2,5,6)
    cnt={}
    for v,t in o.items():
        k=t if signed else tuple(min(abs(x),16) if cb==11 else abs(x) for x in t)
        cnt.setdefault(k,[]).append(v)
    tab={}; bad=0
    for k,v in cnt.items():
        s=len(v); lo=min(v)
        if s&(s-1) or max(v)-lo!=s-1 or lo%s: bad+=1; (print("uneven",cb,k,s,lo) if bad<4 else 0); continue
        l=L-s.bit_length()+1; tab[" ".join(map(str,k))]=(l,lo>>(L-l))
    print("book",cb,"entries",len(tab),"bad",bad,"left",left[:10],"kraft",sum(2.0**-l for l,_ in tab.values()),flush=True)
    json.dump(tab,open(f"book{cb}.json","w"))
