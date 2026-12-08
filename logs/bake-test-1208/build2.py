import json, numpy as np, soundfile as sf, librosa
exec(open('build.py').read().split("LEAD=1.2")[0])   # base, A
V="/home/claude/work/bake1/v/"; O="/home/claude/work/bake1/in/"
A.update(
 squat="She bends her knees deeply and goes down low into a deep squat, hands on her knees, her whole body goes down low and stays low.",
 lowtalk="She is in a deep low squat with bent knees and hands on her knees, staying low while talking excitedly, smiling.",
 armsup="She stretches both arms straight up high above her head, standing tall on her toes, arms stay up high.",
 uptalk="She stands with both arms raised straight up high above her head, arms stay up high in the air while talking excitedly, smiling.")
y,sr=librosa.load(V+"t1.wav",sr=16000,mono=True)
def seg(a,b):
    s=y[int(a*sr):int(b*sr)].copy(); f=int(.015*sr); s[:f]*=np.linspace(0,1,f); s[-f:]*=np.linspace(1,0,f); return s
z=lambda t: np.zeros(int(t*sr))
L={"lowB":([z(1.2),seg(5.4,5.97),z(1.4),seg(5.97,9.3),z(2.4)],[(0,"stand"),(1.3,"squat"),(3.0,"lowtalk"),(6.7,"rise")]),
   "upB":([z(1.2),seg(9.45,9.9),z(1.3),seg(9.9,12.9),z(2.4)],[(0,"stand"),(1.3,"armsup"),(3.0,"uptalk"),(6.1,"lower")])}
jobs=[];meta=json.load(open(O+"meta.json"))
for n,(parts,tl) in L.items():
    d=np.concatenate(parts); sf.write(O+f"{n}.wav",d,sr)
    vs=1.2; ve=len(d)/sr-2.4
    meta[n]=dict(dur=round(len(d)/sr,2),voice_start=vs,voice_end=round(ve,2),tl=tl)
    for seed in (42,7): jobs.append(dict(name=f"{n}_s{seed}",img="/workspace/in/nova_full2.png",wav=f"/workspace/in/{n}.wav",seed=seed,timeline=[[t,base.format(act=A[k])] for t,k in tl]))
json.dump(jobs,open(O+"q_02_bake1b.json","w"),indent=1); json.dump(meta,open(O+"meta.json","w"),indent=1); print({k:v['dur'] for k,v in meta.items()})
