"""Compares four books with the MultimediaWiki page on AAC Huffman tables (saved as HTML, first argument), takes the book for
scale factors from there and checks each entry against the decoder, and finds the borders of the bands at all 12 rates.
Run after probe_books.py in the same folder."""
from probe import *
# compare four books and take the scale factor book from the MultimediaWiki page, then check every entry
t=open(sys.argv[1]).read(); t=html.unescape(re.sub(r"<[^>]+>","",t))
for nm,cb in (("quad_3",3),("pair_5",5),("pair_7",7),("pair_9",9)):
    s=t[t.index("table_"+nm):]; s=s[:s.index("};")]
    rows=[[int(x,0) for x in re.findall(r"-?(?:0x[0-9A-Fa-f]+|\d+)",l)] for l in re.findall(r"\{([^{}]*)\}",s)]
    wiki={" ".join(map(str,r[2:])):[r[1],r[0]] for r in rows}
    own=json.load(open(f"book{cb}.json")); print(nm,len(wiki),"equal" if wiki==own else "DIFFERENT")
s=t[t.index("aac_scalefactor_huffman_table"):]; s=s[:s.index("};")]
rows=[[int(x,0) for x in re.findall(r"-?(?:0x[0-9A-Fa-f]+|\d+)",l)] for l in re.findall(r"\{([^{}]*)\}",s)]
print("sf rows",len(rows),rows[:3],"kraft",sum(2.0**-r[1] for r in rows))
B=json.load(open("book2.json")); one=B["1 0 0 0"]; one=format(one[1],"0%db"%one[0])
good=0; tab={}
for code,l,val in rows:
    for base in (100,160,60):
        d=Dec(); d(SIL); d(SIL)
        bits="000"+"0000"+format(base,"08b")+"0"+"00"+"0"+format(2,"06b")+"0"+format(2,"04b")+format(2,"05b")+"0"+format(code,"0%db"%l)+"000"+one+one+"111"
        a=d(pack(bits)); 
        if a is None: continue
        b=d(SIL); X=mdct(np.concatenate([a,b])*32768.0,8)
        g0=2**((base-100)/4)
        if abs(X[0]/g0-1)>1e-3: continue
        delta=4*np.log2(X[4]/X[0]); 
        if abs(delta-round(delta))<0.02: tab[round(delta)]=[l,code]; good+=1; break
    else: print("not read",code,l,val)
print("scale factor steps read",good,min(tab),max(tab),"value minus step",{r[2]-k for r in rows for k,v in tab.items() if v==[r[1],r[0]]})
json.dump({str(k):v for k,v in sorted(tab.items())},open("booksf.json","w"))
# band borders
CS=np.cos(2*np.pi/256*np.outer(np.arange(128)+.5,np.arange(256)+64.5)); WS=np.sin(np.pi/256*(np.arange(256)+.5))
out={}
for sri in range(12):
    long=[0]; short=[0]
    for nb in range(1,52):
        sec=("0000"+ (format(nb-1,"05b") if nb-1<31 else "11111"+format(nb-32,"05b")) if nb>1 else "")+"0010"+"00001"
        bits="000"+"0000"+format(120,"08b")+"0"+"00"+"0"+format(nb,"06b")+"0"+sec+"0"+"000"
        d=Dec(sri); d(SIL); d(SIL)
        a=d(pack(bits)+b"\xff"*300)
        if a is None: break
        b=d(SIL); X=np.abs(mdct(np.concatenate([a,b])*32768.0)); z=np.nonzero(X>1)[0]
        if not len(z): break
        assert z[0]==long[-1],(sri,nb,z[0],long); long.append(int(z[-1])+1)
        if long[-1]==1024: break
    for nb in range(1,16):
        sec=("0000"+(format(nb-1,"03b") if nb-1<7 else "111"+format(nb-8,"03b")) if nb>1 else "")+"0010"+"001"
        rest="0000"+(format(nb,"03b") if nb<7 else "111"+(format(nb-7,"03b") if nb-7<7 else "111"+format(nb-14,"03b")))
        bits="000"+"0000"+format(120,"08b")+"0"+"10"+"0"+format(nb,"04b")+"0000000"+sec+rest*7+"0"+"000"
        d=Dec(sri); d(SIL); d(SIL)
        a=d(pack(bits)+b"\xff"*60)
        if a is None: break
        b=d(SIL); x=np.concatenate([a,b])*32768.0; X=np.abs(2*(CS@(WS*x[448:704]))); z=np.nonzero(X>1)[0]
        if not len(z): break
        assert z[0]==short[-1],("short",sri,nb,z[0],short); short.append(int(z[-1])+1)
        if short[-1]==128: break
    out[sri]=(long,short); print(sri,len(long)-1,long,len(short)-1,short,flush=True)
json.dump(out,open("bands.json","w"))
