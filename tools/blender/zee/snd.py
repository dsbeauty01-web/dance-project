import numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
sr=48000; L=int(11*sr); t=np.arange(L)/sr; o=np.zeros((L,2)); r=np.random.default_rng(2)
hz=lambda m:440*2**((m-69)/12)
def add(s,at,g,p=0):
    i=int(at*sr); n=min(len(s),L-i)
    if n>0: o[i:i+n,0]+=s[:n]*g*(1-p)**.5; o[i:i+n,1]+=s[:n]*g*(1+p)**.5
def bell(m,d=1.8): x=np.arange(int(d*sr))/sr; f=hz(m); return np.sin(2*np.pi*f*x+1.6*np.exp(-x*7)*np.sin(2*np.pi*f*3.01*x))*np.exp(-x*3.2)*np.minimum(1,x*400)
def pad(ms,d): 
    x=np.arange(int(d*sr))/sr; s=sum(np.sin(2*np.pi*hz(m)*x*(1+e))+.35*np.sin(4*np.pi*hz(m)*x*(1-e)) for m in ms for e in(-.0016,.0019)); return s*np.minimum(1,x/.5)*np.minimum(1,(d-x)/.7)
b=.5; ch=[(48,60,64,67,71),(45,60,64,67,69),(41,57,60,64,69),(43,59,62,67,71),(48,60,64,67,72)]
for i,c in enumerate(ch):
    add(pad(c,2.6),i*2,.030)
    for k in range(8): add(bell(c[1+(k*2+k//4)%4]+12+12*(k%3==2),1.3),i*2+k*.25,.040 if i<4 else .03*max(0,1-k/6),(-1)**k*.5)
for w,ms in((6.25,(76,83)),(6.83,(79,84)),(7.42,(83,88)),(8.0,(84,91,96))):
    for j,m in enumerate(ms): add(bell(m,2.4),w+.06*j,.14,.3*(-1)**j)
n=r.normal(size=int(4.2*sr)); x=np.arange(len(n))/sr; wh=sosfilt(butter(2,[500,2600],'band',fs=sr,output='sos'),n)*np.exp(-((x-2.9)/.75)**2); add(wh,0,.16,.2)
n=r.normal(size=int(2.6*sr)); x=np.arange(len(n))/sr; add(sosfilt(butter(2,[700,3200],'band',fs=sr,output='sos'),n)*np.exp(-((x-1)/.5)**2),8.1,.12,-.2)
for at,f0 in((4.75,520),(4.98,760),(6.75,600),(7.0,820),(7.25,700)):   # little happy chirps
    x=np.arange(int(.16*sr))/sr; f=f0*(1+.5*np.sin(np.pi*x/.16)); ph=2*np.pi*np.cumsum(f)/sr; add((np.sin(ph)+.4*np.sin(2*ph)+.2*np.sin(3*ph))*np.sin(np.pi*x/.16)**.7,at,.09)
ir=r.normal(size=(int(1.8*sr),2))*np.exp(-np.arange(int(1.8*sr))/sr*3.2)[:,None]; wet=np.stack([fftconvolve(o[:,k],ir[:,k])[:L] for k in(0,1)],1); o=o+wet*.012
o*=np.minimum(1,(11-t)/.9)[:,None]; o/=np.abs(o).max()/.8; wavfile.write('/dev/shm/w/zee.wav',sr,(o*32767).astype(np.int16))
