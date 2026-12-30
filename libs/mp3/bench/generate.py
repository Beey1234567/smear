"""Generated sounds: generate.py DIR SECONDS RATE. Clips named generated_* are mix, clicks, sweep and noise for 10 s at 48000 Hz."""
import sys,numpy as np,scipy.signal as ss,wave
d,sec,r=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); n=sec*r; rng=np.random.default_rng(5); t=np.arange(n)/r
def put(name,x):
    x=np.atleast_2d(x).T if x.ndim==1 else x
    w=wave.open(f'{d}/{name}.wav','wb'); w.setnchannels(x.shape[1]); w.setsampwidth(2); w.setframerate(r)
    w.writeframes(np.clip(np.round(x*32767),-32768,32767).astype('<i2').tobytes()); w.close()
def lp(x,f): return ss.sosfilt(ss.butter(4,f/(r/2),output='sos'),x,axis=0)
# chords, drums, bass and a little noise, both channels related
mix=np.zeros((n,2))
beat=int(r*0.25)
for k in range(n//beat):
    e=np.exp(-np.arange(beat*2)/r*rng.uniform(4,14))[:min(beat*2,n-k*beat)]; tt=np.arange(len(e))/r
    f=110*2**(rng.integers(0,30)/12); pan=rng.uniform(.2,.8)
    v=sum(np.sin(2*np.pi*f*h*tt+rng.uniform(0,6))*.5**h for h in range(1,9) if f*h<r/2.2)*e*.4
    if k%2==0: v=v+rng.standard_normal(len(e))*np.exp(-tt*60)*.35
    if k%4==0: v=v+np.sin(2*np.pi*(50+80*np.exp(-tt*30))*tt)*np.exp(-tt*12)*.6
    mix[k*beat:k*beat+len(e)]+=np.stack([v*pan,v*(1-pan)],1)
mix+=lp(rng.standard_normal((n,2)),5000 if r>12000 else 2000)*.01
put('mix',mix*.6)
put('noise',rng.standard_normal((n,2))*.15)
put('sweep',np.stack([.5*ss.chirp(t,40,sec,r*.45),.5*ss.chirp(t,r*.45,sec,40)],1))
c=np.zeros((n,2)); c[::r//3]=.9; c[r//7::r//2,1]=-.8; put('clicks',c)
sp=ss.sawtooth(2*np.pi*np.cumsum(120+30*np.sin(2*np.pi*.7*t))/r); sp=lp(sp,min(3500,r*.4))*(np.sin(2*np.pi*2.3*t)>-.2)*.4; put('voice_mono',sp)
put('loud',np.sign(np.sin(2*np.pi*331*t))[:,None]*np.array([[1.,-1.]]))
put('silence',np.zeros((n,2)))
