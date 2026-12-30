"""Writes tables.blood from the files of the two other scripts in the current folder: gen.py OUT.blood"""
import json, sys
P="./"
R={1:(3,4,-1),2:(3,4,-1),3:(3,4,0),4:(3,4,0),5:(9,2,-4),6:(9,2,-4),7:(8,2,0),8:(8,2,0),9:(13,2,0),10:(13,2,0),11:(17,2,0)}
lens=[];codes=[];at=[0]
for cb in range(1,12):
    b=json.load(open(P+f"book{cb}.json")); rad,dim,lo=R[cb]
    L=[0]*rad**dim; C=[0]*rad**dim
    for k,(l,c) in b.items():
        i=0
        for v in map(int,k.split()): i=i*rad+v-lo
        L[i]=l; C[i]=c
    assert all(L)
    at.append(len(lens)); lens+=L; codes+=C
sf=json.load(open(P+"booksf.json")); SL=[sf[str(i-60)][0] for i in range(121)]; SC=[sf[str(i-60)][1] for i in range(121)]
bands=json.load(open(P+"bands.json"))
def arr(v,w=118,hexa=False):
    out="";line="   "
    for x in v:
        s=" "+(hex(x) if hexa else str(x))+","
        if len(line)+len(s)>w: out+=line+"\n"; line="   "
        line+=s
    return out+line+"\n"
o='''/// The fixed tables of AAC: code words, borders of the scale factor bands.
///
/// They were not copied from a program or from the standard. tools/probe_books.py and tools/probe_bands.py find them by sending
/// made-up packets to a decoder and looking at the sound; docs/aac.md tells how, and what they were compared with.
namespace aac

/// Where each of the eleven books for spectral lines starts in the two tables below; book 0 has no words.
pub const BOOK_AT: [u64; 12] = ['''+", ".join(map(str,at))+f'''

/// Bits of each code word. The place in a book is a number with one digit per line, most significant first: base 3 for
/// the books 1 to 4, then 9, 9, 8, 8, 13, 13, 17. Books 1, 2, 5 and 6 hold signed values, counted from the lowest.
pub const WORD_BITS: [u8; {len(lens)}] = [
'''.replace("\n\n/// Bits","]\n\n/// Bits",1)+arr(lens)+f'''
]

pub const WORDS: [u16; {len(codes)}] = [
'''.replace("\n]","]",1)+arr(codes,hexa=True)+'''
]
'''.replace("\n]","]",1)
o+='''
/// Code words for the step from one scale factor to the next, from -60 to 60.
pub const STEP_BITS: [u8; 121] = [
'''+arr(SL)+''']

pub const STEP_WORDS: [u32; 121] = [
'''+arr(SC,hexa=True)+''']
'''
groups=[]
names={}
def table(v):
    t=tuple(v)
    if t not in names:
        names[t]=len(groups); groups.append(t)
    return names[t]
lo=[];sh=[]
for i in range(12):
    l,s=bands[str(i)]
    if s[-1]!=128: s=s+[128]
    lo.append(table(l)); sh.append(table(s))
o+='''
/// Borders of the bands, one row per kind, for long and for short windows. Behind the last border the rows are filled up.
pub const EDGES: [u16; %d] = [
'''%(len(groups)*52)
for g in groups: o+=arr(list(g)+[g[-1]]*(52-len(g)))
o+=''']

/// Sampling rates by their number in the file, and for each rate the rows of EDGES and the number of bands.
pub const RATES: [u64; 12] = [96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000]
'''
o+=f"pub const LONG_ROW: [u64; 12] = {lo}\npub const LONG_BANDS: [u64; 12] = {[len(groups[i])-1 for i in lo]}\n"
o+=f"pub const SHORT_ROW: [u64; 12] = {sh}\npub const SHORT_BANDS: [u64; 12] = {[len(groups[i])-1 for i in sh]}\n"
open(sys.argv[1],"w").write(o)
# how much signs matter in the signed books
for cb in (1,2,5,6):
    b=json.load(open(P+f"book{cb}.json")); d={}
    for k,(l,c) in b.items(): d.setdefault(tuple(abs(int(x)) for x in k.split()),set()).add(l)
    print(cb,"tuples whose length depends on signs",{k:v for k,v in d.items() if len(v)>1})
