#!/usr/bin/env python3
# pick the best seed per baked line, trim to a neutral end frame, encode like the registry clips (720x1280, crf21, 25 fps) WITH audio
import json,subprocess,sys,numpy as np,cv2,glob,os
M=json.load(open('/home/claude/work/bake1/in/meta.json')); O='/home/claude/work/bake1/out3/'; D='/home/claude/dp-v5/media/energy5/'
res={}
for n in [k for k in M if k.startswith('bk_')]:
    best=None
    for s in (42,7):
        f=O+f'{n}_s{s}.mp4'
        if not os.path.exists(f): continue
        mj=json.load(open(O+f'{n}_s{s}.m.json')); 
        raw=subprocess.check_output(['ffmpeg','-v','error','-i',f,'-vf','fps=25,scale=104:180','-f','rawvideo','-pix_fmt','gray','-'])
        F=np.frombuffer(raw,np.uint8).reshape(-1,180,104).astype(float); d0=np.abs(F-F[0]).mean((1,2)); ve=M[n]['voice_end']
        lo=int((ve+0.3)*25); hi=min(len(F)-1,int((ve+1.3)*25)); k=lo+int(np.argmin(d0[lo:hi+1])) ; 
        score=(mj.get('lip_voice_corr') or 0) - 0.05*(mj.get('mouth_open_silence_frames_over_2pct') or 0)/10 - 0.1*d0[k]/5 - (0.3 if (mj.get('chin_nose_jump_max') or 0)>30 else 0)
        cand=dict(seed=s,end_frame=k,end_s=round((k+1)/25,2),end_diff=round(float(d0[k]),2),score=round(score,3),m=mj)
        if best is None or cand['score']>best['score']: best=cand
    res[n]=best; s=best['seed']
    out=D+f'nova_{n}.mp4'
    subprocess.check_call(['ffmpeg','-v','error','-y','-i',O+f'{n}_s{s}.mp4','-t',str(best['end_s']),'-vf','scale=720:1280:flags=lanczos,fps=25','-c:v','libx264','-preset','slow','-crf','21','-pix_fmt','yuv420p','-g','12','-movflags','+faststart','-c:a','aac','-b:a','128k','-ar','44100','-ac','1',out])
    print(n,'seed',s,'end',best['end_s'],'enddiff',best['end_diff'],'corr',best['m'].get('lip_voice_corr'),'silmouth',best['m'].get('mouth_open_silence_frames_over_2pct'),'motion',best['m'].get('motion'),flush=True)
json.dump(res,open('/home/claude/work/bake1/out3/picked.json','w'),indent=1)
