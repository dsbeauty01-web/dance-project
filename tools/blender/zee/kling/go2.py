exec(open('go.py').read().split("full,mid,face")[0]); s=up('start.png','image/png')
P="Animated feature film shot. The fluffy blue baby cloud dragon hovers in the air, small wings flapping. She lifts one paw high beside her head and waves hello happily, giggles with a big smile, ears bouncing. Then she does a joyful spin in the air leaving a trail of golden sparkles, claps her paws, and leans in close to the camera with curious sparkling eyes, tilting her head. Lively, bouncy, expressive character animation, fur moving softly, clouds drifting, floating islands glowing behind her. Smooth gentle camera."
q=J('https://queue.fal.run/fal-ai/kling-video/v3/pro/image-to-video',dict(prompt=P,start_image_url=s,duration='10',generate_audio=False,negative_prompt='blur, distort, low quality, extra limbs, extra fingers, text, scary')); open('act.json','w').write(json.dumps(q)); t=time.time()
while time.time()-t<560:
    time.sleep(8)
    if J(q['status_url'])['status']=='COMPLETED': r=J(q['response_url']); u.urlretrieve(r['video']['url'],'act.mp4'); print('done',round(time.time()-t)); break
