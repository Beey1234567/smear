#!/usr/bin/env python3
"""Whether picture and sound still belong together: sync.py FILM...

The films are made of one that flashes white for one picture and beeps at the same moment, once a second (docs/dropin.md, "Films that were cut before"). For each file this tells how
late the picture is against the sound, once by the plain tables and the edit list, as ISO/IEC 14496-12 reads them, and once as ffmpeg plays the file.
"""
import struct, subprocess, sys
import numpy as np
def run(*a): return subprocess.run(a,capture_output=True).stdout
def times(f,ig):
    o=run("ffprobe","-v","error",*(["-ignore_editlist","1"] if ig else []),"-select_streams","v","-show_entries","frame=pts_time","-of","csv=p=0",f).decode().split()
    return [float(x.strip(",")) for x in o if x.strip(",")]
def elst(f):
    d=open(f,"rb").read(); out=[]; 
    def w(a,b,t):
        while a+8<=b:
            n,k=struct.unpack(">I4s",d[a:a+8]); h=8
            if n==1:n=struct.unpack(">Q",d[a+8:a+16])[0];h=16
            if n==0:n=b-a
            if k==b"trak":
                t={"pause":0,"start":0,"scale":0,"kind":""}; out.append(t)
            if k in(b"moov",b"trak",b"mdia",b"edts"): w(a+h,a+n,t)
            x=d[a+h:a+n]
            if k==b"mdhd": t["scale"]=struct.unpack(">I",x[12:16])[0]
            if k==b"hdlr" and not t["kind"]: t["kind"]=x[8:12].decode()
            if k==b"elst":
                for i in range(struct.unpack(">I",x[4:8])[0]):
                    l,s=struct.unpack(">Ii",x[8+12*i:16+12*i])
                    if s<0:t["pause"]+=l/1000
                    else:t["start"]=s
            a+=n
    w(0,len(d),None); return {t["kind"]:t["pause"]-t["start"]/t["scale"] for t in out}
def flashes(f,ig):
    w=run("ffmpeg","-v","error",*(["-ignore_editlist","1"] if ig else []),"-i",f,"-map","0:v","-vf","scale=16:16","-fps_mode","passthrough","-f","rawvideo","-pix_fmt","gray","-")
    m=np.frombuffer(w,np.uint8).reshape(-1,256).mean(1); t=times(f,ig); n=min(len(t),len(m))
    return [t[i] for i in range(n) if m[i]>200 and (i==0 or m[i-1]<=200)]
def beeps(f,ig):
    # time of each sample from packets
    p=run("ffmpeg","-v","error",*(["-ignore_editlist","1"] if ig else []),"-i",f,"-map","0:a","-af","aresample=async=1:first_pts=0" if not ig else "anull","-ac","1","-ar","48000","-f","f32le","-")
    x=np.abs(np.frombuffer(p,"<f4")); on=np.flatnonzero(x>0.2); s=[on[0]] if len(on) else []
    for a,b in zip(on,on[1:]):
        if b-a>4800: s.append(b)
    return [i/48000 for i in s]
for f in sys.argv[1:]:
    e=elst(f)
    for name,ig in(("tables",True),("ffmpeg",False)):
        v,a=flashes(f,ig),beeps(f,ig)
        if ig: v=[t+e["vide"] for t in v]; a=[t+e["soun"] for t in a]
        d=[]
        for t in v:
            n=min(a,key=lambda y:abs(y-t)) if a else 9
            if abs(n-t)<0.45 and t>0.05: d.append(n-t)
        print(f"{f:14} {name}: picture is late by {-1000*np.median(d) if d else float('nan'):7.1f} ms; flashes {[round(t,3) for t in v if t>0.05][:4]}")
