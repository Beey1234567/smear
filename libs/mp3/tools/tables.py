"""Writes libs/mp3/tables.blood from the text of "MPEG-Layer3 Bitstream Syntax and Decoding" (Sieler, Sperschneider, 1997):
tables.py TEXT OUT.blood   (TEXT is made with: pdftotext -layout)

The document prints the tables of ISO/IEC 11172-3 and 13818-3. The script checks that every Huffman code is complete and
free of prefixes, and that the scalefactor bands follow each other without gaps."""
import re,sys
L=open(sys.argv[1],encoding='utf-8',errors='replace').read().split('\n')
start=next(i for i,l in enumerate(L) if re.match(r'\s*D\[\s*0\]=',l))
D={}
for l in L[start:]:
    for m in re.finditer(r'D\[\s*(\d+)\]=\s*(-?)\s*(\d+),(\d+)',l):
        D[int(m[1])]=(-1 if m[2] else 1)*float(m[3]+'.'+m[4])
assert len(D)==512
Di=[round(D[i]*65536) for i in range(512)]
assert max(abs(Di[i]/65536-D[i]) for i in range(512))<1e-6
huff={}; cur=None; bands={}
i=start
while i<len(L):
    s=L[i].strip()
    m=re.match(r'Huffman code table (\S+)',s)
    if m: cur=m[1]; huff.setdefault(cur,{}); mode='h'
    m=re.match(r'Layer3 scalefactor bands for ([\d.,]+) ?kHz sampling frequency, (long|short)',s)
    if m: cur=('b',m[1],m[2]); bands[cur]=[]
    if s.startswith('Table 60') or s.startswith('Table 23') or s.startswith('Table 22'): cur=None
    t=s.split()
    if isinstance(cur,str):
        if cur in 'AB' and len(t)==6 and all(re.fullmatch(r'\d+',x) for x in t):
            assert len(t[5])==int(t[4]),(cur,t); huff[cur][tuple(map(int,t[:4]))]=t[5]
        elif cur not in 'AB' and len(t)==4 and all(re.fullmatch(r'\d+',x) for x in t):
            if len(t[3])!=int(t[2]): print('LEN',cur,t,file=sys.stderr)
            huff[cur][tuple(map(int,t[:2]))]=t[3]
        elif cur not in 'AB' and len(t)==3 and all(re.fullmatch(r'\d+',x) for x in t):
            # y and hlen run together in the text
            for a in range(1,len(t[1])):
                if t[1][a:]==str(len(t[2])): huff[cur][(int(t[0]),int(t[1][:a]))]=t[2]; break
            else: print('ROW',cur,t,file=sys.stderr)
        elif cur not in 'AB' and t and all(re.fullmatch(r'\d+',x) for x in t) and len(t)!=1: print('ODD',cur,t,file=sys.stderr)
    elif cur:
        if len(t)==4 and all(re.fullmatch(r'\d+',x) for x in t): bands[cur].append(tuple(map(int,t)))
    i+=1
for k,v in huff.items():
    if k=='0': continue
    cs=list(v.values())
    assert sum(2.0**-len(c) for c in cs)==1 and not any(a is not b and b.startswith(a) for a in cs for b in cs),k
for k,v in bands.items():
    assert all(e-s+1==w for _,w,s,e in v) and all(v[j][3]+1==v[j+1][2] for j in range(len(v)-1)) and [x[0] for x in v]==list(range(len(v))),k
    assert len(v)==(21 if k[2]=='long' else 12)
o=open(sys.argv[2],'w')
def put(doc,name,ty,vals,per):
    o.write(f'\n/// {doc}\npub const {name}: [{ty}; {len(vals)}] = [\n')
    for i in range(0,len(vals),per): o.write('    '+', '.join(map(str,vals[i:i+per]))+',\n')
    o.write(']\n')
o.write('/// Numbers from ISO/IEC 11172-3 and 13818-3, written by tools/tables.py.\nnamespace mp3\n')
put('The synthesis window D, times 65536.','WINDOW','i32',Di,16)
order=['1','2','3','5','6','7','8','9','10','11','12','13','15','16','24']
flat=[]; at=[]
for k in order:
    n=max(x for x,_ in huff[k])+1; at.append((len(flat),n))
    flat+=[len(huff[k][x,y])<<24|int(huff[k][x,y],2) for x in range(n) for y in range(n)]
put('The Huffman codes of all pair tables one after the other, as length * 2^24 + code. In a table of n * n codes the pair (x, y) is at x * n + y.','CODES','u32',flat,10)
put('Where the tables 1, 2, 3, 5 to 13, 15, 16 and 24 start in `CODES`.','CODES_AT','u64',[a for a,_ in at],15)
put('Their number of values, n.','CODES_N','u64',[n for _,n in at],15)
q=[(v>>3&1,v>>2&1,v>>1&1,v&1) for v in range(16)]
put('The codes for four values of 0 or 1, tables A and B, in the same form; v, w, x, y is at v * 8 + w * 4 + x * 2 + y.','QUADS','u32',[len(huff[t][v])<<24|int(huff[t][v],2) for t in 'AB' for v in q],8)
rates=['44.1','48','32','22.05','24','16','11.025','12','8']
long=[]; short=[]
for r in rates:
    l=[x[2] for x in bands['b',r,'long']]+[bands['b',r,'long'][-1][3]+1,576]; h=[x[2] for x in bands['b',r,'short']]+[bands['b',r,'short'][-1][3]+1,192]
    long+=l; short+=h
put('Starts of the 22 scalefactor bands of long blocks, and 576, for 44100, 48000, 32000, 22050, 24000, 16000, 11025, 12000, 8000 Hz.','LONG_BANDS','u64',long,23)
put('Starts of the 13 bands of short blocks, and 192, for the same rates.','SHORT_BANDS','u64',short,14)
