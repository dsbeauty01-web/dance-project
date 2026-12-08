#!/usr/bin/env python3
"""measure.py CLIP NAME -> JSON. pose + face per frame @25fps; meta.json gives voice window and word times (clip time)."""
import sys, json, subprocess, numpy as np, cv2, mediapipe as mp, wave
from mediapipe.tasks.python import vision, BaseOptions
clip, name = sys.argv[1:3]; M = json.load(open("/home/claude/work/bake1/in/meta.json"))[name]
raw = subprocess.check_output(["ffmpeg","-v","error","-i",clip,"-vf","fps=25","-f","rawvideo","-pix_fmt","rgb24","-"])
sz = subprocess.check_output(["ffprobe","-v","error","-select_streams","v","-show_entries","stream=width,height","-of","csv=p=0",clip]).decode().strip().split(","); W_,H_=int(sz[0]),int(sz[1])
F = np.frombuffer(raw,np.uint8).reshape(-1,H_,W_,3)
pl = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path="/root/.nova/models/pose_landmarker_full.task")))
fl = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path="/root/.nova/models/face_landmarker.task")))
R=[]
for i,f in enumerate(F):
    r=dict(t=i/25); pr=pl.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(f)))
    if pr.pose_landmarks:
        L=pr.pose_landmarks[0]; r.update(nose=L[0].y*100,hip=(L[23].y+L[24].y)/2*100,lw=L[15].y*100,rw=L[16].y*100,sh=(L[11].y+L[12].y)/2*100)
        cx,cy=L[0].x*W_,L[0].y*H_; hf=70*W_/416; x0,y0=int(max(0,cx-hf)),int(max(0,cy-hf)); c=f[y0:int(min(H_,cy+hf)),x0:int(min(W_,cx+hf))]
        if c.size:
            up=448/max(1,min(c.shape[:2])); cu=cv2.resize(c,None,fx=up,fy=up,interpolation=cv2.INTER_CUBIC)
            fr=fl.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(cu)))
            if fr.face_landmarks:
                p=np.array([[q.x*cu.shape[1]/up+x0,q.y*cu.shape[0]/up+y0] for q in fr.face_landmarks[0]])
                eye=float(np.linalg.norm(p[33]-p[263])); fh=float(np.linalg.norm(p[152]-p[10]))
                r.update(fh=fh,cn=float(np.linalg.norm(p[152]-p[1]))/eye,cl=float(np.linalg.norm(p[152]-p[17]))/eye,mo=float(np.linalg.norm(p[13]-p[14]))/fh*100,nx=float(p[1,0]),ny=float(p[1,1]),eye=eye)
    R.append(r)
T=np.array([r["t"] for r in R]); out=dict(clip=clip.split("/")[-1],name=name,frames=len(F))
g=np.array([cv2.cvtColor(cv2.resize(f,(320,360)),cv2.COLOR_RGB2GRAY).astype(np.float32) for f in F]); d=np.abs(np.diff(g,axis=0)).mean((1,2))
vs,ve=M["voice_start"],M["voice_end"]; out["motion"]=round(float(d.mean()),3)
out["motion_voice"]=round(float(d[(T[1:]>=vs)&(T[1:]<ve)].mean()),3); out["motion_after"]=round(float(d[T[1:]>=ve].mean()),3)
fh=[r["fh"] for r in R if "fh" in r]; out["face_px"]=round(float(np.median(fh)),1) if fh else None; out["face_found_pct"]=round(100*len(fh)/len(R),1)
cn=np.array([r["cn"] for r in R if "cn" in r]); cl=np.array([r["cl"] for r in R if "cl" in r])
if len(cn)>10:
    out["chin_nose_p95_p5"]=round(float(np.percentile(cn,95)/np.percentile(cn,5)),3); out["chin_lip_p95_p5"]=round(float(np.percentile(cl,95)/np.percentile(cl,5)),3)
    dc=np.abs(np.diff(cn)); out["chin_nose_jump_max"]=round(float(dc.max()/np.median(cn)*100),1)
nx=np.array([[r["nx"],r["ny"],r["eye"]] for r in R if "nx" in r]); 
if len(nx)>5: out["nose_jitter_pct_eye"]=round(float(np.abs(np.diff(nx[:,0])).mean()/nx[:,2].mean()*100),2)
# audio envelope
wf=wave.open(f"/home/claude/work/bake1/in/{name}.wav"); a=np.frombuffer(wf.readframes(wf.getnframes()),np.int16).astype(float)
env=np.array([np.sqrt((a[int(t*16000):int(t*16000)+640]**2).mean()) if int(t*16000)<len(a) else 0 for t in T])
vo=env>300
mo=np.array([r.get("mo",np.nan) for r in R])
ok=~np.isnan(mo)
sil=ok&~vo&((T<vs-0.2)|(T>ve+0.3)); spk=ok&vo
out["mouth_open_speaking_mean"]=round(float(np.nanmean(mo[spk])),2) if spk.any() else None
out["mouth_open_silence_mean"]=round(float(np.nanmean(mo[sil])),2) if sil.any() else None
out["mouth_open_silence_frames_over_2pct"]=int((mo[sil]>2.0).sum()); out["silence_frames"]=int(sil.sum())
best=None
for lag in range(-4,9):
    x=mo[ok]; e=np.roll(env,lag)[ok]
    if len(x)>20 and x.std()>0:
        c=float(np.corrcoef(x,e)[0,1]); 
        if best is None or c>best[0]: best=(c,lag)
out["lip_voice_corr"]=round(best[0],3) if best else None; out["lip_lag_frames"]=best[1] if best else None
# body
ns=np.array([r.get("nose",np.nan) for r in R]); hp=np.array([r.get("hip",np.nan) for r in R]); lw=np.array([r.get("lw",np.nan) for r in R]); rw=np.array([r.get("rw",np.nan) for r in R])
base=np.nanmean(ns[T<0.9]); out["nose_base"]=round(float(base),1)
out["nose_drop_max_pct"]=round(float(np.nanmax(ns)-base),1); out["nose_drop_t"]=round(float(T[np.nanargmax(ns)]),2)
out["nose_drop_t_series"]=[round(float(x-base),1) for x in ns[::5]]
top=np.nanmin(np.vstack([lw,rw]),axis=0); both=(lw<ns)&(rw<ns)
out["both_wrists_above_nose_s"]=round(float(np.nansum(both)/25),2); out["wrists_up_ranges"]=[]
cur=None
for i,b in enumerate(both):
    if b and cur is None: cur=T[i]
    if (not b) and cur is not None: out["wrists_up_ranges"].append([round(float(cur),2),round(float(T[i]),2)]); cur=None
out["start_end_diff"]=round(float(np.abs(g[0]-g[-1]).mean()),2)
print(json.dumps(out)); json.dump(R,open(clip+".track.json","w"))
