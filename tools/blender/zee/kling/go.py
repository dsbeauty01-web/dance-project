import json,urllib.request as u,time,sys,threading
K=open('/dev/shm/fk').read().strip(); H={'Authorization':'Key '+K,'Content-Type':'application/json'}
def J(url,d=None):
    return json.loads(u.urlopen(u.Request(url,json.dumps(d).encode() if d is not None else None,H),timeout=90).read())
def up(p,ct):
    r=J('https://rest.alpha.fal.ai/storage/upload/initiate',{'file_name':p,'content_type':ct}); u.urlopen(u.Request(r['upload_url'],open(p,'rb').read(),{'Content-Type':ct},method='PUT'),timeout=300); return r['file_url']
full,mid,face=up('full.mp4','video/mp4'),up('mid.mp4','video/mp4'),up('face.png','image/png'); print('uploaded',flush=True)
L="Keep the exact same camera move, timing, flight path, islands and composition. Upgrade it into a big-budget animated feature film shot: the fluffy blue-violet baby cloud dragon Zee with cream belly, turquoise eyes, two tiny golden horns and glowing star tail, ultra detailed soft fur moving in the wind, lively expressive face, happy smile, natural blinking, small wings flapping. When she hovers in front of the camera she cheerfully waves one paw, clearly visible beside her head. Real volumetric fluffy clouds, soft moonlight, glowing neon ring stage, sparkling ice crystals, luminous mushrooms, golden sparkles trailing behind her, warm rim light, gentle depth of field. No text, no people."
jobs=[('kling','fal-ai/kling-video/o3/pro/video-to-video/edit',dict(prompt="Edit @Video1. The character is @Image1. "+L,video_url=full,image_urls=[face],keep_audio=False)),
('seedance','bytedance/seedance-2.5/reference-to-video',dict(prompt="Edit @Video1. The character is @Image1. "+L,task='editing',video_urls=[mid],image_urls=[face],resolution='720p',generate_audio=False))]
def run(n,e,d):
    try:
        q=J('https://queue.fal.run/'+e,d); print(n,'queued',q['request_id'],flush=True); open(n+'.json','w').write(json.dumps(q)); t=time.time()
        while time.time()-t<1500:
            time.sleep(8); s=J(q['status_url'])['status']
            if s=='COMPLETED': break
        r=J(q['response_url']); open(n+'.res.json','w').write(json.dumps(r)); u.urlretrieve(r['video']['url'],n+'.mp4'); print(n,'done',round(time.time()-t),'s',flush=True)
    except Exception as x: print(n,'ERR',x,getattr(x,'read',lambda:b'')()[:500],flush=True)
T=[threading.Thread(target=run,args=j) for j in jobs]; [t.start() for t in T]; [t.join() for t in T]
