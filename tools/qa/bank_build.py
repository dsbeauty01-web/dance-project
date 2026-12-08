#!/usr/bin/env python3
# builds media/energy5/nova_body_bank.mp4 (720x1280, 25 fps, GOP 5 for fast seeks) + nova_body_bank.json (segments + her head
# square per bank frame, smoothed), the SoulX still (head square of the first neutral frame) and the studio plate.
import json, subprocess, numpy as np, cv2, os
from PIL import Image, ImageOps
D = '/home/claude/flashtalk-state/wg/release/lab-flashtalk/nova-v5-2026-12-07/renders/'; OUT = '/home/claude/dp-v5/media/energy5/'
T = json.load(open('/home/claude/work/e5/bank/track.json'))
G = [('ft_nova_full_s42.mp4', 70, 168), ('ft_nova_full_s42.mp4', 186, 224), ('ft_nova_full_s42.mp4', 358, 420), ('ft_nova_full_s7.mp4', 69, 187),
     ('ft_nova_full_s7.mp4', 353, 437), ('ft_nova_full_strong_s42.mp4', 382, 421), ('ft_nova_full_strong_s7.mp4', 354, 434), ('ft_nova_full_strong_upearly_s42.mp4', 325, 420)]
C = [('ft_nova_full_s42.mp4', 0, 49), ('ft_nova_full_s7.mp4', 0, 48), ('ft_nova_full_s42.mp4', 581, 620), ('ft_nova_full_s7.mp4', 550, 583), ('ft_nova_full_s7.mp4', 583, 620),
     ('ft_nova_full_strong_s42.mp4', 581, 620), ('ft_nova_full_strong_s7.mp4', 583, 620), ('ft_nova_full_strong_upearly_s42.mp4', 581, 620)]
W, H = 720, 1280; frames = []; segs = []; head = []
def smooth(a, k):
    a = np.array(a, float); out = a.copy(); h = k // 2
    for i in range(len(a)): out[i] = np.nanmean(a[max(0, i - h):i + h + 1])
    return out
for kind, pool in (('calm', C), ('gesture', G)):
    for take, a, b in pool:
        cap = cv2.VideoCapture(D + take); cap.set(cv2.CAP_PROP_POS_FRAMES, a); s0 = len(frames)
        for k in range(a, b + 1):
            ok, im = cap.read(); frames.append(cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4))
        R = T[take]['rows'][a:b + 1]
        cols = [smooth([r[j] if r[j] is not None else np.nan for r in R], 5 if j < 3 else 7) for j in range(4)]
        for i in range(len(R)): head.append([round(float(cols[0][i]), 4), round(float(cols[1][i]), 4), round(float(cols[2][i]), 4), round(float(cols[3][i]), 2)])
        segs.append({'type': kind, 'from': s0, 'to': len(frames) - 1, 'src': f'{take}:{a}-{b}'})
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '25', '-i', '-', '-vf', 'unsharp=5:5:0.5',
                      '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-g', '5', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT + 'nova_body_bank.mp4'], stdin=subprocess.PIPE)
for f in frames: p.stdin.write(f.tobytes())
p.stdin.close(); p.wait()
json.dump({'fps': 25, 'w': W, 'h': H, 'n': len(frames), 'head_note': 'per bank frame: [x centre, y top, side] as fractions of the frame WIDTH for x/side and HEIGHT for y, roll deg (eye line); smoothed 5/7 frames',
           'segments': segs, 'head': head}, open(OUT + 'nova_body_bank.json', 'w'))
# the SoulX still = the head square of the first frame (calm, neutral)
f0 = cv2.cvtColor(frames[0], cv2.COLOR_BGR2RGB); hx, hy, hs, _ = head[0]; S = hs * W; x0 = hx * W - S / 2; y0 = hy * H
Image.fromarray(f0).crop((int(x0), int(y0), int(x0 + S), int(y0 + S))).resize((560, 560), Image.LANCZOS).save('/home/claude/dp-v5/tools/pod/assets/nova_v5_bank_face_ref.png')
# the studio plate around this framing (mirrored empty side strips of the first frame; her centre replaced)
im = Image.fromarray(f0); L = im.crop((0, 0, 150, H)); Rr = im.crop((W - 150, 0, W, H)); Lf, Rf = ImageOps.mirror(L), ImageOps.mirror(Rr)
mid = Image.new('RGB', (W - 300, H)); x = 0
for t in (Rf, Rr, Rf, Rr):
    if x >= mid.width: break
    mid.paste(t, (x, 0)); x += 150
seq = [L, Lf, L, Lf, L, mid, Rr, Rf, Rr, Rf, Rr]; pl = Image.new('RGB', (sum(t.width for t in seq), H)); x = 0
for t in seq: pl.paste(t, (x, 0)); x += t.width
pl.save(OUT + 'studio_plate_bank.jpg', quality=85)
print('frames', len(frames), 'segments', len(segs), {k: round(sum(s['to'] - s['from'] + 1 for s in segs if s['type'] == k) / 25, 1) for k in ('calm', 'gesture')}, 'plate', pl.size, 'head0', head[0])
