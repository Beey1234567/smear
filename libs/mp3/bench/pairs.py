import json,sys,statistics as st
r={(x['clip'],x['name']):x for x in json.load(open(sys.argv[1]))}; q={}
for l in open(sys.argv[2]):
    p=l.split(); q[p[0],p[1]]=float(p[2]) if len(p)>2 else float('nan')
D={k:[] for k in('visqol','visqol_left','visqol_right','peaq')}
for c in sorted({k[0] for k in r}):
    a,b=r[c,'bbmp3'],r[c,'lame']; row=f'{c:28s}'
    for k in D:
        d=(q[c,'bbmp3']-q[c,'lame']) if k=='peaq' else a[k]-b[k] if k in a else None
        row+=f' {k} '+('  -   ' if d is None else f'{d:+.3f}')
        if d is not None and d==d: D[k].append(d)
    print(row, a.get('snr_side'), b.get('snr_side'))
for k,v in D.items():
    if v: print(f'{k:14s} median {st.median(v):+.3f} mean {st.mean(v):+.3f} worst {min(v):+.3f} n {len(v)}')
