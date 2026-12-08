import json, numpy as np, soundfile as sf, librosa
exec(open('/home/claude/work/bake1/build.py').read().split("LEAD=1.2")[0])
A.update(talk="She talks excitedly to the camera with lively open-hand gestures and small bounces, smiling.",
 bye="She waves goodbye high with her right hand and bounces, smiling warmly.",
 cheer="She pumps both fists in the air and bounces happily, big excited smile.",
 energy="She pumps both fists in the air with excitement and bounces to a beat.")
V="/home/claude/work/bake1/v/"; O="/home/claude/work/bake1/in3/"
y,sr=librosa.load(V+"b1.wav",sr=16000,mono=True)
LEAD=0.6; TAIL=1.8
L={ "bk_hello":(0,2.9,[(0,"stand"),(0.2,"hi"),(3.4,"settle")]),
    "bk_explain":(3.9,7.7,[(0,"stand"),(0.4,"talk"),(3.0,"energy"),(4.6,"settle")]),
    "bk_ready":(8.1,9.5,[(0,"stand"),(0.3,"ready"),(2.2,"settle")]),
    "bk_bye":(10.4,14.0,[(0,"stand"),(0.4,"bye"),(4.2,"settle")]),
    "bk_yes":(14.6,17.0,[(0,"stand"),(0.3,"cheer"),(2.8,"settle")]),
    "bk_whoa":(17.6,19.4,[(0,"stand"),(0.3,"cheer"),(2.4,"settle")]),
    "bk_go":(20.1,21.6,[(0,"stand"),(0.3,"cheer"),(2.0,"settle")]) }
jobs=[];meta={}
for n,(a,b,tl) in L.items():
    s=y[int(a*sr):int(b*sr)].copy(); f=int(.015*sr); s[:f]*=np.linspace(0,1,f); s[-f:]*=np.linspace(1,0,f)
    d=np.concatenate([np.zeros(int(LEAD*sr)),s,np.zeros(int(TAIL*sr))]); sf.write(O+n+".wav",d,sr)
    meta[n]=dict(dur=round(len(d)/sr,2),voice_start=LEAD,voice_end=round(LEAD+b-a,2),tl=tl)
    for seed in (42,7): jobs.append(dict(name=f"{n}_s{seed}",img="/workspace/in/nova_full2.png",wav=f"/workspace/in/{n}.wav",seed=seed,timeline=[[t,base.format(act=A[k])] for t,k in tl]))
json.dump(jobs,open(O+"q_03_bake.json","w"),indent=1); json.dump(meta,open(O+"meta3.json","w"),indent=1); print({k:v['dur'] for k,v in meta.items()})
