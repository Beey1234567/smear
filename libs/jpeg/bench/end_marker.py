"""Whether ffmpeg's message "EOI missing" says anything about files of bbjpeg: the same gray pixels as files of bbjpeg and of cjpeg.
end_marker.py BBJPEG LIBJPEG_TURBO_FOLDER WORKDIR"""
import collections, os, random, subprocess, sys
os.makedirs(sys.argv[3], exist_ok=True); os.chdir(sys.argv[3])
random.seed(3); B=sys.argv[1]; T=sys.argv[2]; env=dict(os.environ,LD_LIBRARY_PATH=T+"/lib64")
ff=lambda f,*o: b"EOI missing" in subprocess.run(["ffmpeg","-v","warning","-nostdin",*o,"-i",f,"-f","null","-"],capture_output=True).stderr
rows=[]
for w,h in [(700,16),(130,1100),(40,520),(33,300),(320,240),(640,480)]:
  for kind in("noise","flat","steps"):
    for q in("1","50","85","100"):
      n=w*h; px=random.randbytes(n) if kind=="noise" else bytes([77])*n if kind=="flat" else bytes((i//8%2)*255 for i in range(n))
      open("g.pgm","wb").write(b"P5\n%d %d\n255\n"%(w,h)+px); open("g.raw","wb").write(px)
      subprocess.run([B,"encode","--size",f"{w}x{h}","--format","gray","--quality",q,"g.raw","-o","a.jpg"],check=True)
      subprocess.run([T+"/bin/cjpeg","-quality",q,"-outfile","b.jpg","g.pgm"],check=True,env=env,stderr=subprocess.DEVNULL)
      r=[]
      for f in("a.jpg","b.jpg"):
        d=open(f,"rb").read(); r+=[len(d),d[-2:]==b"\xff\xd9",ff(f),ff(f,"-f","image2"),ff(f,"-f","mjpeg")]
      rows.append((w,h,kind,q,*r))
c=collections.Counter()
for r in rows:
    c["own: marker is there",r[5]]+=1; c["own pipe",r[6]]+=1; c["own image2",r[7]]+=1; c["own mjpeg",r[8]]+=1; c["turbo pipe",r[11]]+=1; c["turbo image2",r[12]]+=1; c["turbo mjpeg",r[13]]+=1
for k,v in sorted(c.items(),key=str): print(k,v)
print("own, with message: ", sorted((r[4],r[4]/(r[0]*r[1])) for r in rows if r[6])[-3:]); print("own, silent:", sorted((r[4],round(r[4]/(r[0]*r[1]),3)) for r in rows if not r[6])[:4])
print("turbo, with message:", sorted((r[9],round(r[9]/(r[0]*r[1]),3)) for r in rows if r[11])[-4:]); print("turbo, silent:", sorted((r[9],round(r[9]/(r[0]*r[1]),3)) for r in rows if not r[11])[:4])
