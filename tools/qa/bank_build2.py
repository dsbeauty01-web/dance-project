#!/usr/bin/env python3
# bank v2: pieces typed by what she says. round-1 FlashTalk talking takes (framing nova_full) + round-2/3 silent move clips
# (framing nova_full2, mapped into the round-1 framing: scale 1030/1080, offset (17, 59) px at 720x1280, the margin from the
# round-1 first frame = the same studio). Per bank frame: head square [x centre, y top, side, roll] + neutral flag (body close to
# her neutral pose: a piece may be left there without a visible jump).
import json, subprocess, numpy as np, cv2, mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions
from PIL import Image, ImageOps
LAB = '/home/claude/flashtalk-state/wg/release/lab-flashtalk/nova-v5-2026-12-07/'; R1 = LAB + 'renders/'; OUT = '/home/claude/dp-v5/media/energy5/'
W, H = 720, 1280; S2 = 1030 / 1080; OX, OY = round(W * (1 - S2) / 2), round(H * 50 / 1080)
det = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path='/root/.nova/models/face_landmarker.task'), running_mode=vision.RunningMode.IMAGE, num_faces=1))
def read(path, a=0, b=None, conv=False, back=None):
    cap = cv2.VideoCapture(path); cap.set(cv2.CAP_PROP_POS_FRAMES, a); out = []; k = a
    while b is None or k <= b:
        ok, im = cap.read()
        if not ok: break
        if conv:
            sm = cv2.resize(im, (round(W * S2), round(H * S2)), interpolation=cv2.INTER_AREA); f = back.copy()
            f[OY:OY + sm.shape[0], OX:OX + sm.shape[1]] = sm[:H - OY, :W - 2 * OX] if OY + sm.shape[0] > H else sm; out.append(f)
        else: out.append(cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4))
        k += 1
    return out
def head(f):
    c = f[0:int(H * 0.55)]; c2 = cv2.resize(c, None, fx=1.4, fy=1.4, interpolation=cv2.INTER_CUBIC)
    r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(c2, cv2.COLOR_BGR2RGB)))
    if not r.face_landmarks: return None
    P = np.array([[l.x * c2.shape[1] / 1.4, l.y * c2.shape[0] / 1.4] for l in r.face_landmarks[0]])
    fh = P[:, 1].max() - P[:, 1].min(); side = fh / 0.375; cx = (P[:, 0].min() + P[:, 0].max()) / 2; e = P[263] - P[33]
    return [cx / W, (P[152, 1] - 0.73 * side) / H, side / W, float(np.degrees(np.arctan2(e[1], e[0])))]
def smooth(a, k):
    a = np.array(a, float); o = a.copy(); h = k // 2
    for i in range(len(a)): o[i] = np.nanmean(a[max(0, i - h):i + h + 1])
    return o
back = read(R1 + 'ft_nova_full_s42.mp4', 0, 0)[0]
neutral_ref = cv2.cvtColor(cv2.resize(back, (416, 720)), cv2.COLOR_BGR2GRAY).astype(np.float32)
P = [  # (type, source, a, b, converted)
 ('wave', LAB + 'round3/best/hi_wave_big_s2026_1080x1920.mp4', 0, None, True),
 ('low', LAB + 'round2/best/demo_low_s42_1080x1920.mp4', 0, None, True),
 ('lean', LAB + 'round3/best/ready_lean_s1234_1080x1920.mp4', 0, None, True),
 ('up', R1 + 'ft_nova_full_s42.mp4', 358, 420, False), ('up', R1 + 'ft_nova_full_s7.mp4', 353, 437, False), ('up', R1 + 'ft_nova_full_strong_s42.mp4', 382, 421, False),
 ('up', R1 + 'ft_nova_full_strong_s7.mp4', 354, 434, False), ('up', R1 + 'ft_nova_full_strong_upearly_s42.mp4', 325, 420, False),
 ('talk', R1 + 'ft_nova_full_s42.mp4', 70, 168, False), ('talk', R1 + 'ft_nova_full_s7.mp4', 69, 187, False),
 ('listen', R1 + 'ft_nova_full_s42.mp4', 186, 224, False), ('listen', R1 + 'ft_nova_full_s7.mp4', 186, 230, False),
 ('listen', R1 + 'ft_nova_full_s42.mp4', 0, 49, False), ('listen', R1 + 'ft_nova_full_s7.mp4', 0, 48, False),
 ('listen', R1 + 'ft_nova_full_s42.mp4', 581, 620, False), ('listen', R1 + 'ft_nova_full_strong_s7.mp4', 583, 620, False)]
frames, segs, heads, neu, mot = [], [], [], [], []
for typ, src, a, b, conv in P:
    F = read(src, a, b, conv, back); s0 = len(frames); hs = [head(f) for f in F]
    cols = [smooth([h[j] if h else np.nan for h in hs], 5 if j < 3 else 7) for j in range(4)]
    g0 = None
    for i, f in enumerate(F):
        g = cv2.cvtColor(cv2.resize(f, (416, 720)), cv2.COLOR_BGR2GRAY).astype(np.float32)
        d = float(np.abs(g[200:] - neutral_ref[200:]).mean()); neu.append(1 if d < 3.0 else 0)
        mot.append(float(np.abs(g - g0).mean()) if g0 is not None else 0.0); g0 = g
        heads.append([round(float(cols[j][i]), 4) if np.isfinite(cols[j][i]) else None for j in range(3)] + [round(float(cols[3][i]), 2) if np.isfinite(cols[3][i]) else 0.0])
    frames += F; segs.append({'type': typ, 'from': s0, 'to': len(frames) - 1, 'src': src.split('/')[-1] + f':{a}-{b}', 'mot': round(float(np.mean(mot[s0 + 1:])), 2),
                              'face': round(sum(1 for h in hs if h) / len(hs), 3)})
    print(segs[-1], flush=True)
# fill head gaps (no face found) from the nearest frame
for i in range(len(heads)):
    if heads[i][0] is None:
        j = min((k for k in range(len(heads)) if heads[k][0] is not None), key=lambda k: abs(k - i)); heads[i] = heads[j][:]
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '25', '-i', '-', '-vf', 'unsharp=5:5:0.5',
                      '-c:v', 'libx264', '-preset', 'slow', '-crf', '23', '-g', '10', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT + 'nova_body_bank.mp4'], stdin=subprocess.PIPE)
for f in frames: p.stdin.write(f.tobytes())
p.stdin.close(); p.wait()
json.dump({'fps': 25, 'w': W, 'h': H, 'n': len(frames), 'v': 2, 'head_note': 'per frame [x centre, y top, side] (x/side of WIDTH, y of HEIGHT), roll deg; neu = body near her neutral pose',
           'segments': segs, 'head': heads, 'neu': neu}, open(OUT + 'nova_body_bank.json', 'w'))
print('frames', len(frames), {t: round(sum(s['to'] - s['from'] + 1 for s in segs if s['type'] == t) / 25, 1) for t in ('wave', 'low', 'lean', 'up', 'talk', 'listen')})
