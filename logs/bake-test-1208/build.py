import json, numpy as np, soundfile as sf, librosa, sys
V="/home/claude/work/bake1/v/"; O="/home/claude/work/bake1/in/"
base=("A cute 3D Pixar-style animated girl with pink wavy hair, a black backwards cap, a purple hoodie, dark grey joggers and pink sneakers "
 "is talking excitedly to the camera in a purple neon dance studio, full body shot from head to feet, front view, high movement intensity, energetic and playful, "
 "eyes wide open and bright, head nods and tilts, big happy smile, lively facial expressions, her mouth moves with her speech and closes between phrases. {act} "
 "Only the foreground character is moving, the background remains static.")
A=dict(
 stand="She stands relaxed and ready, light breathing, a small happy bounce, smiling at the camera.",
 hi="She waves hello high with her right hand and bounces up and down with excitement.",
 dance="She pumps both fists in the air and bounces happily to a beat.",
 settle="She settles back into a relaxed standing pose with both arms down at her sides, smiling at the camera.",
 low="She bends her knees deeply and goes down low into a deep squat, hands on her knees, her whole body goes down low and stays low.",
 rise="She stands back up tall, arms down at her sides, smiling and breathing.",
 up="She stretches both arms straight up high above her head, standing tall on her toes, arms stay up high.",
 lower="She lowers her arms back down to her sides, standing relaxed, smiling.",
 ready="She leans forward toward the camera with both open hands, eyebrows raised, big excited smile.")
LEAD=1.2; TAIL=2.2
# line: (name, cut_a, cut_b, voice_start_in_take, timeline[(t,act)])
L=[("hello",0.0,4.85,0.0,[(0,"stand"),(0.5,"hi"),(2.9,"dance"),(5.6,"settle")]),
   ("low",5.4,9.3,5.54,[(0,"stand"),(0.4,"low"),(4.6,"rise")]),
   ("up",9.45,12.9,9.66,[(0,"stand"),(0.5,"up"),(4.0,"lower")]),
   ("ready",13.1,14.5,13.32,[(0,"stand"),(0.7,"ready"),(3.0,"settle")])]
y,sr=librosa.load(V+"t1.wav",sr=16000,mono=True)
jobs=[];meta={}
for n,a,b,vs,tl in L:
    seg=y[int(a*sr):int(b*sr)].copy(); f=int(.02*sr); seg[:f]*=np.linspace(0,1,f); seg[-f:]*=np.linspace(1,0,f)
    d=np.concatenate([np.zeros(int(LEAD*sr)),seg,np.zeros(int(TAIL*sr))]); sf.write(O+f"{n}.wav",d,sr)
    meta[n]=dict(dur=round(len(d)/sr,2),voice_start=round(LEAD+vs-a,2),voice_end=round(LEAD+(b-a),2),tl=tl)
    for seed in (42,7):
        jobs.append(dict(name=f"{n}_s{seed}",img="/workspace/in/nova_full2.png",wav=f"/workspace/in/{n}.wav",seed=seed,
            timeline=[[t,base.format(act=A[k])] for t,k in tl]))
json.dump(jobs,open(O+"q_01_bake1.json","w"),indent=1); json.dump(meta,open(O+"meta.json","w"),indent=1); print(json.dumps(meta))
