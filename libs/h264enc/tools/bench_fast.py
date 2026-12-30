"""Times the fast encoder of two builds in turns: python3 bench_fast.py OLD NEW OUT.json CLIPS"""
import json,os,resource,shutil,statistics as st,subprocess,sys,time
old,new,out,clips=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4:]
res={}
def run(t,f):
    o='/dev/shm/fast.mp4'
    if os.path.exists(o): os.remove(o)
    a=resource.getrusage(resource.RUSAGE_CHILDREN); s=time.perf_counter()
    subprocess.run([t,f,'-o',o],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    w=time.perf_counter()-s; b=resource.getrusage(resource.RUSAGE_CHILDREN)
    return w,b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime,open(o,'rb').read()
for c in clips:
    n=os.path.basename(c)[:-4]; f='/dev/shm/fast.y4m'; shutil.copy(c,f)
    r={'old':[],'new':[]}
    assert run(old,f)[2]==run(new,f)[2]
    for i in range(10):
        for k,t in ([('old',old),('new',new)] if i%2 else [('new',new),('old',old)]):
            w,p,_=run(t,f); r[k].append((w,p))
    os.remove(f)
    res[n]={k:{'median':st.median(x[0] for x in v),'min':min(x[0] for x in v),'max':max(x[0] for x in v),'cpu':st.median(x[1] for x in v)} for k,v in r.items()}
    e=res[n]; print(n,*["%s %.3f (%.3f-%.3f) cpu %.3f"%(k,x['median'],x['min'],x['max'],x['cpu']) for k,x in e.items()],"share %.3f cpu %.3f"%(e['new']['median']/e['old']['median'],e['new']['cpu']/e['old']['cpu']),flush=True)
json.dump(res,open(out,'w'),indent=1)
